// Converting a mouse position on the preview to pixel coordinates of the image.
//
// The preview is scaled to fit the panel (CSS max-width / max-height) and
// centered, so the screen position of a point differs from its image position
// by an offset (the margin around the <img>) and a scale factor.
// getBoundingClientRect() of the <img> gives exactly where the picture is drawn
// on screen, so subtracting its left/top removes every margin at once.

function clamp(value, min, max) {
  return Math.min(Math.max(value, min), max)
}

// clientX/Y: mouse position on the page; rect: the <img> bounding rect;
// natural: { width, height } of the image in pixels (naturalWidth/Height).
export function previewToImage(clientX, clientY, rect, natural) {
  const scaleX = natural.width / rect.width
  const scaleY = natural.height / rect.height
  const x = (clientX - rect.left) * scaleX
  const y = (clientY - rect.top) * scaleY
  // Clamped, so a drag that leaves the preview ends at the image edge.
  return {
    x: clamp(Math.round(x), 0, natural.width),
    y: clamp(Math.round(y), 0, natural.height),
  }
}

// Two corners of a drag (in any direction) -> top-left corner and size.
export function rectFromPoints(start, end) {
  return {
    x: Math.min(start.x, end.x),
    y: Math.min(start.y, end.y),
    width: Math.abs(end.x - start.x),
    height: Math.abs(end.y - start.y),
  }
}
