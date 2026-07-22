import io
import uuid

import qrcode


def generate_qr_token() -> str:
    return str(uuid.uuid4())


def generate_qr_png(data: str) -> bytes:
    """Encode any string (gate token, payment URL, UPI intent) as a PNG QR."""
    img = qrcode.make(data)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()
