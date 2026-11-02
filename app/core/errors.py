"""Errors raised by the processing and source layers.

Each error carries a human-readable message that the interface shows to the user.
The web layer maps these classes to HTTP status codes (see app/api/errors.py).
"""


class VisionError(Exception):
    """Base class for all expected, user-facing errors of the application."""


class ImageLoadError(VisionError):
    """The file cannot be read: wrong path or unsupported format."""


class ImageDecodeError(VisionError):
    """The data was read but is not a valid image (e.g. a corrupted file)."""


class ImageEncodeError(VisionError):
    """The image cannot be encoded to the requested format."""


class ImageSaveError(VisionError):
    """The result could not be written (bad directory, permissions, format)."""


class SourceUnavailableError(VisionError):
    """A video file or camera cannot be opened (missing, not a video, no device)."""


class SourceReadError(VisionError):
    """An opened source failed to deliver a frame (e.g. camera disconnected)."""


class FrameOutOfRangeError(VisionError):
    """The requested video frame index does not exist."""


class UnsupportedImageError(VisionError):
    """The image type is valid but not supported by the chosen method."""


class InvalidParameterError(VisionError):
    """A method parameter has a value the method cannot use (e.g. scale factor 0)."""


class OutputTooLargeError(VisionError):
    """The result would exceed the accepted size limits; checked before computing it."""


class InvalidRoiError(VisionError):
    """The region of interest is empty or does not lie inside the image."""


class ConfigLoadError(VisionError):
    """A configuration file cannot be found or read."""


class ConfigFormatError(VisionError):
    """A configuration file is not valid JSON or has invalid parameter values."""


class ConfigSaveError(VisionError):
    """A configuration file could not be written (bad directory, permissions)."""
