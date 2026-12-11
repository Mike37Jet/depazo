from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

THUMBNAIL_MAX_SIZE = (640, 1280)
THUMBNAIL_QUALITY = 75
ACCEPTED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})


class UnreadablePhotoError(ValueError):
    pass


def webp_thumbnail(photo: bytes) -> bytes:
    try:
        with Image.open(BytesIO(photo), formats=sorted(ACCEPTED_FORMATS)) as image:
            upright = ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
        raise UnreadablePhotoError("the photo is not a readable image") from error
    upright.thumbnail(THUMBNAIL_MAX_SIZE)
    output = BytesIO()
    upright.save(output, format="WEBP", quality=THUMBNAIL_QUALITY)
    return output.getvalue()
