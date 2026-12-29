export const difficultyLevels = ['入门', '基础', '进阶', '困难', '挑战'].map(
  (label, index) => ({ value: index + 1, label }),
)

export function getDifficultyLevel(value: number | null) {
  return difficultyLevels.find((level) => level.value === value)
}

export function difficultyLabel(value: number | null) {
  return getDifficultyLevel(value)?.label ?? '未定级'
}
