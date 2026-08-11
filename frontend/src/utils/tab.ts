/**
 * 生成唯一标签实例 id（时间戳 + 自增序号）。
 * 用于多开跳转 URL 的 `_t` 参数：同毫秒连点也会生成不同值，
 * 避免 Vue Router 因 URL 完全相同而忽略第二次导航。
 */
let _tabSeq = 0

export function nextTabId(): string {
  _tabSeq += 1
  return `${Date.now()}-${_tabSeq}`
}
