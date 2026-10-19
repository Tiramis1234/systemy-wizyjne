import { describe, expect, it } from 'vitest'
import { previewToImage, rectFromPoints } from './roi.js'

// A 640 x 420 image shown at half size (320 x 210 on screen), centered in a
// wider frame, so the <img> starts 100 px from the left and 50 px from the top
// of the page: that offset is the margin the mapping has to remove.
const rect = { left: 100, top: 50, width: 320, height: 210 }
const natural = { width: 640, height: 420 }

describe('previewToImage', () => {
  it('maps the top-left corner of the preview to pixel (0, 0)', () => {
    expect(previewToImage(100, 50, rect, natural)).toEqual({ x: 0, y: 0 })
  })

  it('removes the margin and multiplies by the display scale', () => {
    // 10 px into the preview = 20 px in the image (scale 640 / 320 = 2).
    expect(previewToImage(110, 60, rect, natural)).toEqual({ x: 20, y: 20 })
  })

  it('maps the bottom-right corner to the image size', () => {
    expect(previewToImage(420, 260, rect, natural)).toEqual({ x: 640, y: 420 })
  })

  it('clamps points outside the preview to the image edges', () => {
    expect(previewToImage(0, 1000, rect, natural)).toEqual({ x: 0, y: 420 })
  })

  it('rounds to whole pixels', () => {
    expect(previewToImage(100.3, 50.8, rect, natural)).toEqual({ x: 1, y: 2 })
  })
})

describe('rectFromPoints', () => {
  it('gives the top-left corner and size for any drag direction', () => {
    const expected = { x: 10, y: 20, width: 30, height: 40 }
    expect(rectFromPoints({ x: 10, y: 20 }, { x: 40, y: 60 })).toEqual(expected)
    expect(rectFromPoints({ x: 40, y: 60 }, { x: 10, y: 20 })).toEqual(expected)
  })

  it('gives an empty rectangle for a click without dragging', () => {
    expect(rectFromPoints({ x: 5, y: 5 }, { x: 5, y: 5 })).toEqual({
      x: 5,
      y: 5,
      width: 0,
      height: 0,
    })
  })
})
