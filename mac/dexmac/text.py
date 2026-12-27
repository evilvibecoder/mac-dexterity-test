"""Apple's text reader (Vision), in the shape autofisch/screentext.py expects."""
import io

import numpy as np

from .access import pooled


class MacTextReader:
    """Takes the place of screentext.TextReader; one per thread that reads. Nothing leaves the Mac."""

    def __init__(self) -> None:
        import Vision
        self.V = Vision

    @pooled
    def read(self, image, scale: int = 1, timeout: float = 4.0):
        from autofisch.screentext import Line
        from PIL import Image
        import Foundation
        img = np.asarray(image)[:, :, :3]
        if scale > 1:
            img = img.repeat(scale, axis=0).repeat(scale, axis=1)
        h, w = img.shape[:2]
        if h < 8 or w < 8:
            return []
        f = io.BytesIO()
        Image.fromarray(np.ascontiguousarray(img[:, :, ::-1])).save(f, "PNG", compress_level=1)
        raw = f.getvalue()
        request = self.V.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(self.V.VNRequestTextRecognitionLevelAccurate)
        request.setUsesLanguageCorrection_(False)            # fish names are no dictionary words
        request.setRecognitionLanguages_(["en-US"])
        request.setMinimumTextHeight_(min(1 / 32, 7.0 / h))  # normally text under 1/32 of the picture is skipped
        handler = self.V.VNImageRequestHandler.alloc().initWithData_options_(
            Foundation.NSData.dataWithBytes_length_(raw, len(raw)), None)
        ok, err = handler.performRequests_error_([request], None)
        if not ok:
            raise OSError(f"text reader error: {err}")
        lines = []
        for found in request.results() or ():
            best = found.topCandidates_(1)
            text = str(best[0].string()).strip() if best else ""
            if not text:
                continue
            b = found.boundingBox()                          # parts of the picture, from the bottom left
            x, y = b.origin.x * w, (1 - b.origin.y - b.size.height) * h
            lines.append(Line(text, *(int(round(v / scale)) for v in (x, y, b.size.width * w, b.size.height * h))))
        return sorted(lines, key=lambda l: (l.y, l.x))
