export type LongitudeLatitude = [number, number]
export type FaultPart = LongitudeLatitude[]
export type FaultBoundingBox = [number, number, number, number]

const COORDINATE_EPSILON = 1e-10

function samePoint(
  left: LongitudeLatitude,
  right: LongitudeLatitude,
): boolean {
  return (
    Math.abs(left[0] - right[0]) <= COORDINATE_EPSILON &&
    Math.abs(left[1] - right[1]) <= COORDINATE_EPSILON
  )
}

function clipSegmentToBoundingBox(
  start: LongitudeLatitude,
  end: LongitudeLatitude,
  bbox: FaultBoundingBox,
): [LongitudeLatitude, LongitudeLatitude] | null {
  const [minimumLongitude, minimumLatitude, maximumLongitude, maximumLatitude] =
    bbox
  const deltaLongitude = end[0] - start[0]
  const deltaLatitude = end[1] - start[1]
  const p = [
    -deltaLongitude,
    deltaLongitude,
    -deltaLatitude,
    deltaLatitude,
  ]
  const q = [
    start[0] - minimumLongitude,
    maximumLongitude - start[0],
    start[1] - minimumLatitude,
    maximumLatitude - start[1],
  ]

  let entering = 0
  let leaving = 1
  for (let index = 0; index < p.length; index += 1) {
    if (p[index] === 0) {
      if (q[index] < 0) return null
      continue
    }

    const ratio = q[index] / p[index]
    if (p[index] < 0) entering = Math.max(entering, ratio)
    else leaving = Math.min(leaving, ratio)
    if (entering > leaving) return null
  }

  const clippedStart: LongitudeLatitude = [
    start[0] + entering * deltaLongitude,
    start[1] + entering * deltaLatitude,
  ]
  const clippedEnd: LongitudeLatitude = [
    start[0] + leaving * deltaLongitude,
    start[1] + leaving * deltaLatitude,
  ]
  return samePoint(clippedStart, clippedEnd)
    ? null
    : [clippedStart, clippedEnd]
}

export function clipFaultPartToBoundingBox(
  part: FaultPart,
  bbox: FaultBoundingBox,
): FaultPart[] {
  if (part.length < 2) return []

  const clippedParts: FaultPart[] = []
  for (let index = 1; index < part.length; index += 1) {
    const clippedSegment = clipSegmentToBoundingBox(
      part[index - 1],
      part[index],
      bbox,
    )
    if (!clippedSegment) continue

    const currentPart = clippedParts.at(-1)
    if (currentPart && samePoint(currentPart.at(-1)!, clippedSegment[0])) {
      if (!samePoint(currentPart.at(-1)!, clippedSegment[1])) {
        currentPart.push(clippedSegment[1])
      }
    } else {
      clippedParts.push(clippedSegment)
    }
  }
  return clippedParts
}

export function clipFaultPartsToBoundingBox(
  parts: FaultPart[],
  bbox: FaultBoundingBox,
): FaultPart[] {
  return parts.flatMap((part) => clipFaultPartToBoundingBox(part, bbox))
}

export function faultPartMidpoint(part: FaultPart): LongitudeLatitude {
  const segmentLengths = part.slice(1).map(([longitude, latitude], index) => {
    const previous = part[index]
    return Math.hypot(longitude - previous[0], latitude - previous[1])
  })
  const totalLength = segmentLengths.reduce((sum, length) => sum + length, 0)
  if (totalLength === 0) return part[Math.floor(part.length / 2)]

  const targetLength = totalLength / 2
  let accumulatedLength = 0
  for (let index = 0; index < segmentLengths.length; index += 1) {
    const segmentLength = segmentLengths[index]
    if (accumulatedLength + segmentLength >= targetLength) {
      const ratio = (targetLength - accumulatedLength) / segmentLength
      const start = part[index]
      const end = part[index + 1]
      return [
        start[0] + (end[0] - start[0]) * ratio,
        start[1] + (end[1] - start[1]) * ratio,
      ]
    }
    accumulatedLength += segmentLength
  }
  return part.at(-1)!
}

export function longestFaultPart(parts: FaultPart[]): FaultPart {
  const length = (part: FaultPart): number =>
    part.slice(1).reduce((sum, [longitude, latitude], index) => {
      const previous = part[index]
      return sum + Math.hypot(longitude - previous[0], latitude - previous[1])
    }, 0)
  return parts.reduce((longest, part) =>
    length(part) > length(longest) ? part : longest,
  )
}
