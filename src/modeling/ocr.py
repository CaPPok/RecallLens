"""CPU RapidOCR adapter, with explicit PP-OCRv5 Latin recognition configuration."""
import numpy as np
from PIL import Image
from src.preprocessing.image_preprocessing import variants

MODEL_CONFIG = {
    'Det.engine_type': 'onnxruntime',
    'Det.ocr_version': 'PP-OCRv5',
    'Det.lang_type': 'ch',
    'Det.model_type': 'mobile',
    'Cls.engine_type': 'onnxruntime',
    'Cls.ocr_version': 'PP-OCRv4',
    'Cls.lang_type': 'ch',
    'Cls.model_type': 'mobile',
    'Rec.engine_type': 'onnxruntime',
    'Rec.ocr_version': 'PP-OCRv5',
    'Rec.lang_type': 'latin',
    'Rec.model_type': 'mobile',
    'EngineConfig.onnxruntime.use_cuda': False,
    'Global.use_det': True,
    'Global.use_cls': True,
    'Global.use_rec': True,
}
MODEL_NAME = 'PP-OCRv5 mobile / Latin (RapidOCR, ONNX Runtime CPU)'

class RapidEngine:
    """Load once; return the existing text/confidence/polygon interface."""
    def __init__(self, device='cpu'):
        if device.lower() != 'cpu':
            raise ValueError('This OCR configuration supports CPU only; use --device cpu.')
        try:
            from rapidocr import RapidOCR, EngineType, LangDet, LangCls, LangRec, ModelType, OCRVersion
            import onnxruntime
        except ImportError as e:
            raise RuntimeError('Install OCR dependencies: python -m pip install -r requirements-ocr.txt') from e
        params = dict(MODEL_CONFIG)
        # Enum-valued configuration is supported by RapidOCR 3.10.0.
        for stage, lang in [('Det', LangDet.CH), ('Cls', LangCls.CH), ('Rec', LangRec.LATIN)]:
            params[f'{stage}.engine_type'] = EngineType.ONNXRUNTIME
            params[f'{stage}.model_type'] = ModelType.MOBILE
            params[f'{stage}.lang_type'] = lang
            params[f'{stage}.ocr_version'] = OCRVersion.PPOCRV4 if stage == 'Cls' else OCRVersion.PPOCRV5
        self.model = RapidOCR(params=params)

    def recognize(self, arr):
        a = np.asarray(arr)
        if a.dtype != np.uint8 or (a.ndim != 2 and (a.ndim != 3 or a.shape[2] != 3)):
            raise ValueError('Expected uint8 RGB or grayscale image.')
        # PIL makes input color order unambiguous; RapidOCR handles RGB -> BGR.
        result = self.model(Image.fromarray(a).convert('RGB'), use_det=True, use_cls=True, use_rec=True)
        if result is None:
            return []
        texts, scores, boxes = result.txts, result.scores, result.boxes
        if texts is None or len(texts) == 0:
            return []
        if scores is None or boxes is None or not (len(texts) == len(scores) == len(boxes)):
            raise ValueError('RapidOCR returned inconsistent text/score/box lengths.')
        return [{'text': str(t), 'confidence': float(s), 'polygon': np.asarray(p).tolist()}
                for t, s, p in zip(texts, scores, boxes)]


def recognize_image(engine, image, variant='original'):
    return engine.recognize(variants(image)[variant])
