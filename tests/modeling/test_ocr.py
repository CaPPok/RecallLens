"""Adapter contract tests; no model download and no inference accuracy claim."""
import sys
from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
import pytest
from src.modeling.ocr import RapidEngine


def test_rapid_configuration_and_rgb_gray(monkeypatch):
    result = SimpleNamespace(txts=('Số lô: 0125',), scores=(0.9,), boxes=np.array([[[0,0],[9,0],[9,3],[0,3]]]))
    model = Mock(return_value=result)
    ctor = Mock(return_value=model)
    monkeypatch.setitem(sys.modules, 'rapidocr', SimpleNamespace(
        RapidOCR=ctor, EngineType=SimpleNamespace(ONNXRUNTIME='onnxruntime'),
        LangDet=SimpleNamespace(CH='ch'), LangCls=SimpleNamespace(CH='ch'),
        LangRec=SimpleNamespace(LATIN='latin'), ModelType=SimpleNamespace(MOBILE='mobile'),
        OCRVersion=SimpleNamespace(PPOCRV4='PP-OCRv4', PPOCRV5='PP-OCRv5')))
    monkeypatch.setitem(sys.modules, 'onnxruntime', SimpleNamespace())
    engine = RapidEngine()
    params = ctor.call_args.kwargs['params']
    assert params['Rec.lang_type'] == 'latin'
    assert params['Rec.ocr_version'] == 'PP-OCRv5'
    assert params['Det.ocr_version'] == 'PP-OCRv5'
    assert params['Cls.ocr_version'] == 'PP-OCRv4'
    assert all(params[f'{s}.engine_type']=='onnxruntime' for s in ('Det','Cls','Rec'))
    rgb = np.array([[[30,40,50]]], dtype=np.uint8)
    assert engine.recognize(rgb) == [{'text':'Số lô: 0125','confidence':0.9,'polygon':[[0,0],[9,0],[9,3],[0,3]]}]
    assert model.call_args.args[0].getpixel((0,0)) == (30,40,50)
    engine.recognize(np.array([[20]], dtype=np.uint8))
    assert model.call_args.args[0].getpixel((0,0)) == (20,20,20)
    model.return_value = SimpleNamespace(txts=None, scores=None, boxes=None)
    assert engine.recognize(rgb) == []
    model.return_value = SimpleNamespace(txts=('abc',), scores=(), boxes=None)
    with pytest.raises(ValueError, match='inconsistent'):
        engine.recognize(rgb)


def test_rapid_cpu_only():
    with pytest.raises(ValueError, match='CPU only'):
        RapidEngine('gpu')
