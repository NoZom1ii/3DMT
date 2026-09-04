export const MATLAB_COLOR_MINIMUM_OHM_M = 1
export const MATLAB_COLOR_MAXIMUM_OHM_M = 10_000
export const MATLAB_JET_COLOR_COUNT = 64

export type RgbColor = readonly [red: number, green: number, blue: number]

function createMatlabJet(size: number): RgbColor[] {
  const quarter = Math.ceil(size / 4)
  const rampUp = Array.from({ length: quarter }, (_, index) => (index + 1) / quarter)
  const plateau = Array.from({ length: quarter - 1 }, () => 1)
  const rampDown = Array.from({ length: quarter }, (_, index) => (quarter - index) / quarter)
  const intensity = [...rampUp, ...plateau, ...rampDown]
  const greenOffset = Math.ceil(quarter / 2) - (size % 4 === 1 ? 1 : 0)
  const greenRows = intensity
    .map((_, index) => greenOffset + index + 1)
    .filter((row) => row <= size)
  const redRows = greenRows.map((row) => row + quarter).filter((row) => row <= size)
  const blueRows = intensity
    .map((_, index) => greenOffset + index + 1 - quarter)
    .filter((row) => row >= 1)
  const colors: [number, number, number][] = Array.from(
    { length: size },
    () => [0, 0, 0],
  )

  redRows.forEach((row, index) => {
    colors[row - 1][0] = intensity[index]
  })
  greenRows.forEach((row, index) => {
    colors[row - 1][1] = intensity[index]
  })
  const blueIntensityOffset = intensity.length - blueRows.length
  blueRows.forEach((row, index) => {
    colors[row - 1][2] = intensity[blueIntensityOffset + index]
  })
  return colors
}

export const MATLAB_REVERSED_JET_64: readonly RgbColor[] = Object.freeze(
  createMatlabJet(MATLAB_JET_COLOR_COUNT).reverse(),
)

export function matlabReversedJetColorIndex(
  valueOhmM: number,
  minimumOhmM: number,
  maximumOhmM: number,
): number {
  if (valueOhmM > maximumOhmM) return MATLAB_JET_COLOR_COUNT - 1
  if (valueOhmM < minimumOhmM) return 0
  const logarithmicMinimum = Math.log10(minimumOhmM)
  const logarithmicMaximum = Math.log10(maximumOhmM)
  const logarithmicValue = Math.log10(valueOhmM)
  return Math.round(
    ((logarithmicValue - logarithmicMinimum) /
      (logarithmicMaximum - logarithmicMinimum)) *
      (MATLAB_JET_COLOR_COUNT - 1),
  )
}

export function matlabReversedJetColor(
  valueOhmM: number,
  minimumOhmM: number,
  maximumOhmM: number,
): RgbColor {
  return MATLAB_REVERSED_JET_64[
    matlabReversedJetColorIndex(valueOhmM, minimumOhmM, maximumOhmM)
  ]
}

export function matlabReversedJetCssGradient(): string {
  const stops = MATLAB_REVERSED_JET_64.map((color, index) => {
    const position = (index / (MATLAB_JET_COLOR_COUNT - 1)) * 100
    const rgb = color.map((channel) => Math.round(channel * 255)).join(', ')
    return `rgb(${rgb}) ${position.toFixed(4)}%`
  })
  return `linear-gradient(90deg, ${stops.join(', ')})`
}
