"""App-independent interface for TV4. UI must show candidates and sources, not safety claims."""
from src.modeling.extraction import extract,to_query
from src.modeling.ocr import recognize_image

def analyze_images(engine,matcher,images,variant='original',corrections=None,scope_verified=False):
    lines=[]
    for i,im in enumerate(images):
        for line in recognize_image(engine,im,variant):lines.append(dict(line,image_index=i))
    fields=extract(lines);query=to_query(fields,corrections,scope_verified)
    return {'ocr_lines':lines,'fields':fields,'query':query,'decision':matcher.match(query,'M2')}
