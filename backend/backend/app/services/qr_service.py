import io
import logging
import qrcode
from PIL import Image

logger = logging.getLogger(__name__)


def generate_qr_code_buffer(data: str, box_size: int = 10, border: int = 2) -> io.BytesIO:
    """
    Generate a high-quality QR code image and return it as an in-memory BytesIO buffer.
    
    :param data: The text or verification URL to encode in the QR code.
    :param box_size: Size of each QR code box in pixels.
    :param border: Border width in boxes.
    :return: BytesIO buffer containing the PNG image.
    """
    try:
        qr = qrcode.QRCode(
            version=None,  # Auto-determine best version based on data length
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=box_size,
            border=border,
        )
        qr.add_data(data)
        qr.make(fit=True)

        img = qr.make_image(fill_color="#0F172A", back_color="white")
        
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)
        return buffer
    except Exception as e:
        logger.error(f"Failed to generate QR code for data '{data}': {e}", exc_info=True)
        raise RuntimeError(f"QR code generation failed: {e}") from e


def generate_qr_code_bytes(data: str) -> bytes:
    """
    Generate a QR code image and return raw PNG bytes.
    """
    buf = generate_qr_code_buffer(data)
    return buf.getvalue()
