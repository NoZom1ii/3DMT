export const BACKGROUND_OPACITY = 0.3
export const DEFAULT_RESISTIVE_OPACITY = 0.65
export const CONDUCTIVE_SHELL_MINIMUM_OPACITY = 0.7
const CONDUCTIVE_SECOND_RING_OPACITY = 0.85

interface OpacityRequest {
  valueOhmM: number
  colorMinimumOhmM: number
  colorMaximumOhmM: number
  conductiveThresholdOhmM: number | null
  resistiveThresholdOhmM: number | null
  conductiveShellOpacity: number
}

export interface ConductiveShellRequest {
  valuesByLayer: readonly (readonly number[])[]
  horizontalCellShape: readonly [number, number]
  hiddenShallowLayerCount: number
  colorMinimumOhmM: number
  colorMaximumOhmM: number
  conductiveThresholdOhmM: number | null
  resistiveThresholdOhmM: number | null
}

export function opacityForCell(request: OpacityRequest): number {
  return opacityForResistivity(
    request.valueOhmM,
    request.colorMinimumOhmM,
    request.colorMaximumOhmM,
    request.conductiveThresholdOhmM,
    request.resistiveThresholdOhmM,
    request.conductiveShellOpacity,
  )
}

export function opacityForResistivity(
  valueOhmM: number,
  minimumOhmM: number,
  maximumOhmM: number,
  conductiveThresholdOhmM: number | null,
  resistiveThresholdOhmM: number | null,
  conductiveShellOpacity = 1,
): number {
  const hasExplicitThreshold =
    conductiveThresholdOhmM !== null || resistiveThresholdOhmM !== null
  if (hasExplicitThreshold) {
    if (
      conductiveThresholdOhmM !== null &&
      valueOhmM <= conductiveThresholdOhmM
    ) {
      return clamp01(conductiveShellOpacity)
    }
    if (
      resistiveThresholdOhmM !== null &&
      valueOhmM >= resistiveThresholdOhmM
    ) {
      return 1
    }
    return 0
  }

  const normalized = logarithmicPosition(valueOhmM, minimumOhmM, maximumOhmM)
  if (normalized <= 0.32) return clamp01(conductiveShellOpacity)
  if (normalized >= 0.78) return DEFAULT_RESISTIVE_OPACITY
  return BACKGROUND_OPACITY
}

export function isSelectedByThresholds(
  valueOhmM: number,
  conductiveThresholdOhmM: number | null,
  resistiveThresholdOhmM: number | null,
): boolean {
  if (conductiveThresholdOhmM === null && resistiveThresholdOhmM === null) {
    return true
  }
  return (
    (conductiveThresholdOhmM !== null && valueOhmM <= conductiveThresholdOhmM) ||
    (resistiveThresholdOhmM !== null && valueOhmM >= resistiveThresholdOhmM)
  )
}

export function buildConductiveShellOpacities(
  request: ConductiveShellRequest,
): Float32Array[] {
  const [northingCount, eastingCount] = request.horizontalCellShape
  const layerSize = northingCount * eastingCount
  const depthCount = request.valuesByLayer.length
  const totalCellCount = depthCount * layerSize
  const selected = new Uint8Array(totalCellCount)
  const boundary = new Uint8Array(totalCellCount)
  const result = Array.from(
    { length: depthCount },
    () => new Float32Array(layerSize).fill(1),
  )
  const defaultCombined =
    request.conductiveThresholdOhmM === null &&
    request.resistiveThresholdOhmM === null

  for (let depth = request.hiddenShallowLayerCount; depth < depthCount; depth += 1) {
    const values = request.valuesByLayer[depth]
    for (let horizontal = 0; horizontal < layerSize; horizontal += 1) {
      const value = values[horizontal]
      const isConductive = defaultCombined
        ? logarithmicPosition(
            value,
            request.colorMinimumOhmM,
            request.colorMaximumOhmM,
          ) <= 0.32
        : request.conductiveThresholdOhmM !== null &&
          value <= request.conductiveThresholdOhmM
      if (isConductive) selected[depth * layerSize + horizontal] = 1
    }
  }

  function neighbourIndices(index: number): number[] {
    const depth = Math.floor(index / layerSize)
    const horizontal = index % layerSize
    const northing = Math.floor(horizontal / eastingCount)
    const easting = horizontal % eastingCount
    const neighbours: number[] = []
    if (depth > request.hiddenShallowLayerCount) neighbours.push(index - layerSize)
    if (depth + 1 < depthCount) neighbours.push(index + layerSize)
    if (northing > 0) neighbours.push(index - eastingCount)
    if (northing + 1 < northingCount) neighbours.push(index + eastingCount)
    if (easting > 0) neighbours.push(index - 1)
    if (easting + 1 < eastingCount) neighbours.push(index + 1)
    return neighbours
  }

  for (let index = 0; index < totalCellCount; index += 1) {
    if (!selected[index]) continue
    const depth = Math.floor(index / layerSize)
    const horizontal = index % layerSize
    const northing = Math.floor(horizontal / eastingCount)
    const easting = horizontal % eastingCount
    const touchesVisibleBoundary =
      depth === request.hiddenShallowLayerCount ||
      depth + 1 === depthCount ||
      northing === 0 ||
      northing + 1 === northingCount ||
      easting === 0 ||
      easting + 1 === eastingCount
    if (
      touchesVisibleBoundary ||
      neighbourIndices(index).some((neighbour) => !selected[neighbour])
    ) {
      boundary[index] = 1
      result[depth][horizontal] = CONDUCTIVE_SHELL_MINIMUM_OPACITY
    }
  }

  for (let index = 0; index < totalCellCount; index += 1) {
    if (!selected[index] || boundary[index]) continue
    if (neighbourIndices(index).some((neighbour) => boundary[neighbour])) {
      const depth = Math.floor(index / layerSize)
      const horizontal = index % layerSize
      result[depth][horizontal] = CONDUCTIVE_SECOND_RING_OPACITY
    }
  }
  return result
}

function logarithmicPosition(
  valueOhmM: number,
  minimumOhmM: number,
  maximumOhmM: number,
): number {
  if (valueOhmM <= minimumOhmM) return 0
  if (valueOhmM >= maximumOhmM) return 1
  return clamp01(
    (Math.log10(valueOhmM) - Math.log10(minimumOhmM)) /
      (Math.log10(maximumOhmM) - Math.log10(minimumOhmM)),
  )
}

function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value))
}
