"""Optional OCR for scanned PDFs and photos (rapidocr-onnxruntime: pip only, no Tesseract install)."""
_engine = None


class OCRUnavailable(Exception):
    pass


def ocr_image(img_bytes):
    global _engine
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        raise OCRUnavailable("This looks like a scanned document. To read scans, install OCR with: python -m pip install rapidocr-onnxruntime, then restart the backend.")
    _engine = _engine or RapidOCR()
    res, _ = _engine(img_bytes, use_cls=False)  # skipping the rotation check is ~30% faster
    if not res: return ""
    lines = []  # group words that sit on the same visual line
    for box, text, _c in sorted(res, key=lambda r: (r[0][0][1], r[0][0][0])):
        y, h = box[0][1], abs(box[2][1] - box[0][1]) or 1
        if lines and abs(y - lines[-1][0]) < h * 0.6: lines[-1][1].append((box[0][0], text))
        else: lines.append([y, [(box[0][0], text)]])
    return "\n".join(" ".join(t for _, t in sorted(l[1])) for l in lines)


def warm():
    """Load the OCR model in the background when the server starts, so the first scan isn't slow."""
    global _engine
    try:
        from rapidocr_onnxruntime import RapidOCR
        _engine = _engine or RapidOCR()
    except Exception:
        pass
