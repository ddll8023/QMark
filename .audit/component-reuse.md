# 组件复用审查 · 工作底稿

- 目标项目：`H:\code\QMark\frontend`
- 生成时间：2026-12-14 15:19:13
- 扫描文件：75
- 候选命中：401（**需逐条判定，非最终结论**）
- 已沉淀组件：25 个（索引：`components/_index.md`）

> 由 `audit_component_reuse.py` 自动生成。仅做静态文本检索，不解析 AST、
> 不执行目标代码、不启动服务；所有命中须经语义复核才能定性。

## 一、命中清单（逐条判定）

### general（323）

1. `src\main.ts:28` — `duplicate-implementation`
   - 源码：`const button = target?.closest<HTMLButtonElement>('.qm-code-copy')`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
2. `src\components\AuthorDetail.vue:64` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
3. `src\components\AuthorDetail.vue:64` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
4. `src\components\AuthorDetail.vue:81` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
5. `src\components\AuthorDetail.vue:81` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
6. `src\components\AuthorDetail.vue:97` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
7. `src\components\AuthorDetail.vue:97` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
8. `src\components\AuthorDialog.vue:32` — `native-input-text`
   - 源码：`<label>姓名<input v-model.trim="draft.name" class="qm-input" maxlength="191" required /></label>`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
9. `src\components\AuthorDialog.vue:33` — `native-input-text`
   - 源码：`<label>别名<input v-model="draft.aliases" class="qm-input" maxlength="512" /></label>`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
10. `src\components\AuthorDialog.vue:34` — `native-input-text`
   - 源码：`<label>生卒信息<input v-model="draft.lifespan" class="qm-input" maxlength="128" /></label>`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
11. `src\components\AuthorList.vue:97` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
12. `src\components\AuthorList.vue:134` — `native-button`
   - 源码：`<button type="button" class="qm-table-title-btn" @click="emit('open', person.id)">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
13. `src\components\AuthorList.vue:134` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-table-title-btn" @click="emit('open', person.id)">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
14. `src\components\AuthorList.vue:142` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
15. `src\components\AuthorList.vue:142` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
16. `src\components\AuthorPicker.vue:52` — `native-input-text`
   - 源码：`<input v-model="keyword" class="qm-input" aria-label="搜索作者" placeholder="输入姓名或别名添加署名" maxlength="191" :disabled="creating" @keydown.enter.prevent />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
17. `src\components\AuthorPicker.vue:61` — `native-input-text`
   - 源码：`<input v-model="lifespan" class="qm-input" aria-label="新作者生卒" placeholder="生卒信息（同名时用于区分）" maxlength="128" @keydown.enter.prevent />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
18. `src\components\BookChapterImportDialog.vue:140` — `native-input-text`
   - 源码：`<input type="file" accept=".txt,.md,.markdown,text/plain,text/markdown" hidden @change="onFileSelected" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
19. `src\components\BookChapterImportDialog.vue:174` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
20. `src\components\BookChapterImportDialog.vue:174` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
21. `src\components\BookDialog.vue:344` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
22. `src\components\BookDialog.vue:344` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
23. `src\components\BookDialog.vue:350` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
24. `src\components\BookDialog.vue:350` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
25. `src\components\BookDialog.vue:373` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
26. `src\components\BookDialog.vue:373` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
27. `src\components\BookDialog.vue:387` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
28. `src\components\BookDialog.vue:401` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
29. `src\components\BookDialog.vue:401` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
30. `src\components\BookDialog.vue:419` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
31. `src\components\BookDialog.vue:419` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
32. `src\components\BookDialog.vue:437` — `native-input-text`
   - 源码：`<input v-model="tagsText" class="qm-input" placeholder="如：计算机, 经典, 工具书" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
33. `src\components\BookDialog.vue:441` — `native-button`
   - 源码：`<button type="button" class="qm-book-fold-btn" @click="editionOpen = !editionOpen">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
34. `src\components\BookDialog.vue:441` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-book-fold-btn" @click="editionOpen = !editionOpen">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
35. `src\components\BookDialog.vue:452` — `native-input-text`
   - 源码：`<input v-model="editionStatement" class="qm-input" placeholder="如：中华书局点校本" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
36. `src\components\BookDialog.vue:457` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
37. `src\components\BookDialog.vue:467` — `native-input-text`
   - 源码：`<input v-model="editionDownloadNote" class="qm-input" placeholder="如：提取码 abcd" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
38. `src\components\BookDialog.vue:471` — `native-input-text`
   - 源码：`<input v-model="editionIsbn13" class="qm-input" placeholder="978..." />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
39. `src\components\BookDialog.vue:477` — `native-input-text`
   - 源码：`<input v-model="editionPublisher" class="qm-input" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
40. `src\components\BookDialog.vue:481` — `native-input-text`
   - 源码：`<input v-model="editionPubDate" class="qm-input" placeholder="如：2023-05" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
41. `src\components\BookDialog.vue:488` — `native-button`
   - 源码：`<button type="button" class="qm-book-fold-btn" @click="metaOpen = !metaOpen">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
42. `src\components\BookDialog.vue:488` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-book-fold-btn" @click="metaOpen = !metaOpen">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
43. `src\components\BookDialog.vue:495` — `native-input-text`
   - 源码：`<input v-model="subtitle" class="qm-input" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
44. `src\components\BookDialog.vue:499` — `native-input-text`
   - 源码：`<input v-model="originalTitle" class="qm-input" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
45. `src\components\BookDialog.vue:505` — `native-input-text`
   - 源码：`<input v-model="language" class="qm-input" placeholder="中文 / 文言 / English" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
46. `src\components\BookDialog.vue:509` — `native-input-text`
   - 源码：`<input v-model="series" class="qm-input" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
47. `src\components\BookDialog.vue:513` — `native-input-text`
   - 源码：`<input v-model="seriesIndex" class="qm-input" placeholder="如 1 或 2.5" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
48. `src\components\BookDialog.vue:519` — `native-input-text`
   - 源码：`<input v-model="startedAt" class="qm-input" placeholder="YYYY-MM-DD" maxlength="10" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
49. `src\components\BookDialog.vue:523` — `native-input-text`
   - 源码：`<input v-model="finishedAt" class="qm-input" placeholder="YYYY-MM-DD" maxlength="10" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
50. `src\components\BookDialog.vue:528` — `native-input-text`
   - 源码：`<input v-model="coverUrl" class="qm-input" placeholder="https://..." />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
51. `src\components\BookEditionDialog.vue:136` — `native-input-text`
   - 源码：`<input v-model="editionStatement" class="qm-input" placeholder="如：第 3 版 / 精装版" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
52. `src\components\BookEditionDialog.vue:142` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
53. `src\components\BookEditionDialog.vue:153` — `native-input-text`
   - 源码：`<input v-model="downloadNote" class="qm-input" placeholder="如：提取码 1234 / 无水印版" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
54. `src\components\BookEditionDialog.vue:159` — `native-input-text`
   - 源码：`<input v-model="publisher" class="qm-input" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
55. `src\components\BookEditionDialog.vue:163` — `native-input-text`
   - 源码：`<input v-model="pubDate" class="qm-input" placeholder="如：2024-01" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
56. `src\components\BookEditionDialog.vue:170` — `native-input-text`
   - 源码：`<input v-model="isbn13" class="qm-input" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
57. `src\components\BookEditionDialog.vue:174` — `native-input-text`
   - 源码：`<input v-model="isbn10" class="qm-input" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
58. `src\components\BookEditionDialog.vue:178` — `native-input-text`
   - 源码：`<input v-model="pageCount" class="qm-input" placeholder="如：420" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
59. `src\components\BookReaderView.vue:368` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
60. `src\components\BookReaderView.vue:368` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
61. `src\components\BookReaderView.vue:374` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
62. `src\components\BookReaderView.vue:374` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
63. `src\components\BookReaderView.vue:443` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
64. `src\components\BookShelfDialog.vue:98` — `native-input-text`
   - 源码：`<input ref="nameRef" v-model="name" class="qm-input" maxlength="128" placeholder="如：明清史料" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
65. `src\components\CategoryDialog.vue:69` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
66. `src\components\ContextMenu.vue:118` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
67. `src\components\ContextMenu.vue:118` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
68. `src\components\DocumentDialog.vue:143` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
69. `src\components\DocumentDialog.vue:143` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
70. `src\components\DocumentDialog.vue:151` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
71. `src\components\DocumentDialog.vue:151` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
72. `src\components\DocumentDialog.vue:168` — `native-input-text`
   - 源码：`<input ref="titleRef" v-model="titleValue" class="qm-input" maxlength="200" aria-label="文档标题" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
73. `src\components\DocumentEditor.vue:1130` — `native-button`
   - 源码：`<button type="button" class="qm-fmt-btn" title="二级标题" @click="insertSnippet('h2')">H2</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
74. `src\components\DocumentEditor.vue:1130` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-fmt-btn" title="二级标题" @click="insertSnippet('h2')">H2</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
75. `src\components\DocumentEditor.vue:1131` — `native-button`
   - 源码：`<button type="button" class="qm-fmt-btn" title="三级标题" @click="insertSnippet('h3')">H3</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
76. `src\components\DocumentEditor.vue:1131` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-fmt-btn" title="三级标题" @click="insertSnippet('h3')">H3</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
77. `src\components\DocumentEditor.vue:1132` — `native-button`
   - 源码：`<button type="button" class="qm-fmt-btn" title="加粗" @click="insertSnippet('bold')">B</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
78. `src\components\DocumentEditor.vue:1132` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-fmt-btn" title="加粗" @click="insertSnippet('bold')">B</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
79. `src\components\DocumentEditor.vue:1133` — `native-button`
   - 源码：`<button type="button" class="qm-fmt-btn" title="斜体" @click="insertSnippet('italic')">I</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
80. `src\components\DocumentEditor.vue:1133` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-fmt-btn" title="斜体" @click="insertSnippet('italic')">I</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
81. `src\components\DocumentEditor.vue:1134` — `native-button`
   - 源码：`<button type="button" class="qm-fmt-btn" title="行内代码" @click="insertSnippet('code')">`</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
82. `src\components\DocumentEditor.vue:1134` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-fmt-btn" title="行内代码" @click="insertSnippet('code')">`</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
83. `src\components\DocumentEditor.vue:1135` — `native-button`
   - 源码：`<button type="button" class="qm-fmt-btn" title="代码块" @click="insertSnippet('codeblock')">{ }</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
84. `src\components\DocumentEditor.vue:1135` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-fmt-btn" title="代码块" @click="insertSnippet('codeblock')">{ }</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
85. `src\components\DocumentEditor.vue:1137` — `native-button`
   - 源码：`<button type="button" class="qm-fmt-btn" title="引用块" @click="insertSnippet('quote')">&gt;</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
86. `src\components\DocumentEditor.vue:1137` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-fmt-btn" title="引用块" @click="insertSnippet('quote')">&gt;</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
87. `src\components\DocumentEditor.vue:1138` — `native-button`
   - 源码：`<button type="button" class="qm-fmt-btn" title="任务项" @click="insertSnippet('task')">[ ]</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
88. `src\components\DocumentEditor.vue:1138` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-fmt-btn" title="任务项" @click="insertSnippet('task')">[ ]</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
89. `src\components\DocumentEditor.vue:1139` — `native-button`
   - 源码：`<button type="button" class="qm-fmt-btn" title="公式块" @click="insertSnippet('math')">∑</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
90. `src\components\DocumentEditor.vue:1139` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-fmt-btn" title="公式块" @click="insertSnippet('math')">∑</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
91. `src\components\DocumentList.vue:278` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
92. `src\components\DocumentList.vue:278` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
93. `src\components\DocumentList.vue:287` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
94. `src\components\DocumentList.vue:287` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
95. `src\components\DocumentList.vue:308` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
96. `src\components\DocumentList.vue:308` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
97. `src\components\ExportDialog.vue:48` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
98. `src\components\ExportDialog.vue:48` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
99. `src\components\LibraryListView.vue:55` — `native-button`
   - 源码：`<button type="button" class="qm-lib-open" @click="emit('open', category.id)">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
100. `src\components\LibraryListView.vue:55` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-lib-open" @click="emit('open', category.id)">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
101. `src\components\LibraryListView.vue:66` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
102. `src\components\LibraryListView.vue:66` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
103. `src\components\OutlinePanel.vue:208` — `native-input-text`
   - 源码：`<input v-model="query" type="search" placeholder="筛选章节…" aria-label="筛选章节" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
104. `src\components\OutlinePanel.vue:238` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
105. `src\components\OutlinePanel.vue:238` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
106. `src\components\OutlinePanel.vue:247` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
107. `src\components\OutlinePanel.vue:247` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
108. `src\components\QmButton.vue:51` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
109. `src\components\QmButton.vue:51` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
110. `src\components\QmFilterPopover.vue:25` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
111. `src\components\QmFilterPopover.vue:25` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
112. `src\components\QmPagination.vue:29` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
113. `src\components\QmPagination.vue:29` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
114. `src\components\QmPagination.vue:41` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
115. `src\components\QmPagination.vue:41` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
116. `src\components\QmRelationPicker.vue:238` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
117. `src\components\QmRelationPicker.vue:238` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
118. `src\components\QmRelationPicker.vue:246` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
119. `src\components\QmRelationPicker.vue:246` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
120. `src\components\QmRelationPicker.vue:254` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
121. `src\components\QmRelationPicker.vue:254` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
122. `src\components\QmRelationPicker.vue:269` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
123. `src\components\QmRelationPicker.vue:269` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
124. `src\components\QmRelationPicker.vue:285` — `native-input-text`
   - 源码：`<input v-model="query" class="qm-input qm-rp-search" type="text" spellcheck="false" placeholder="搜索文档标题" aria-label="搜索文档标题" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
125. `src\components\QmRelationPicker.vue:287` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
126. `src\components\QmRelationPicker.vue:287` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
127. `src\components\QmRelationPicker.vue:306` — `native-button`
   - 源码：`<button type="button" class="qm-rp-row qm-rp-whole" @click="pickWhole">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
128. `src\components\QmRelationPicker.vue:306` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-rp-row qm-rp-whole" @click="pickWhole">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
129. `src\components\QmRelationPicker.vue:315` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
130. `src\components\QmRelationPicker.vue:315` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
131. `src\components\QmRelationPicker.vue:326` — `native-button`
   - 源码：`<button type="button" class="qm-rp-node-t" @click="pickSection(row.anchor, row.title)">{{ row.title }}</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
132. `src\components\QmRelationPicker.vue:326` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-rp-node-t" @click="pickSection(row.anchor, row.title)">{{ row.title }}</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
133. `src\components\QmSelect.vue:160` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
134. `src\components\QmSelect.vue:160` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
135. `src\components\QmSelect.vue:186` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
136. `src\components\QmTreeSelect.vue:302` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
137. `src\components\QmTreeSelect.vue:302` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
138. `src\components\QmTreeSelect.vue:339` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
139. `src\components\QmTreeSelect.vue:366` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
140. `src\components\QmTreeSelect.vue:366` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
141. `src\components\QuestionDialog.vue:350` — `native-button`
   - 源码：`<button type="button" class="qm-qjson-toggle" :aria-expanded="jsonOpen" @click="toggleJson">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
142. `src\components\QuestionDialog.vue:350` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-qjson-toggle" :aria-expanded="jsonOpen" @click="toggleJson">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
143. `src\components\QuestionDialog.vue:378` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
144. `src\components\QuestionDialog.vue:378` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
145. `src\components\QuestionDialog.vue:405` — `native-input-text`
   - 源码：`<input v-model="option.content" class="qm-input" :aria-label="`选项 ${option.key}`" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
146. `src\components\QuestionDialog.vue:406` — `native-button`
   - 源码：`<button type="button" class="qm-mini danger" :disabled="options.length <= 2" @click="removeOption(index)">删除</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
147. `src\components\QuestionDialog.vue:406` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini danger" :disabled="options.length <= 2" @click="removeOption(index)">删除</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
148. `src\components\QuestionDialog.vue:408` — `native-button`
   - 源码：`<button type="button" class="qm-mini qm-qadd" @click="addOption">＋ 增加选项</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
149. `src\components\QuestionDialog.vue:408` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini qm-qadd" @click="addOption">＋ 增加选项</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
150. `src\components\QuestionDialog.vue:427` — `native-button`
   - 源码：`<button type="button" :aria-label="`移除 ${linkLabel(link)}`" @click="removeLink(index)">✕</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
151. `src\components\QuestionDialog.vue:427` — `duplicate-implementation`
   - 源码：`<button type="button" :aria-label="`移除 ${linkLabel(link)}`" @click="removeLink(index)">✕</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
152. `src\components\QuestionDialog.vue:430` — `native-button`
   - 源码：`<button type="button" class="qm-mini qm-qadd" @click="pickerOpen = true">＋ 添加关联</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
153. `src\components\QuestionDialog.vue:430` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini qm-qadd" @click="pickerOpen = true">＋ 添加关联</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
154. `src\components\QuestionPanel.vue:86` — `native-button`
   - 源码：`<button type="button" class="qm-qpanel-chip" :class="{ active: scope === 'doc' }" @click="scope = 'doc'">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
155. `src\components\QuestionPanel.vue:86` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-qpanel-chip" :class="{ active: scope === 'doc' }" @click="scope = 'doc'">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
156. `src\components\QuestionPanel.vue:90` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
157. `src\components\QuestionPanel.vue:90` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
158. `src\components\QuestionPanel.vue:104` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
159. `src\components\QuestionPanel.vue:104` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
160. `src\components\QuestionPanel.vue:117` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
161. `src\components\QuestionPanel.vue:117` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
162. `src\components\QuestionPreview.vue:60` — `native-button`
   - 源码：`<button v-else type="button" class="qm-qb-reveal" @click="revealed = true">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
163. `src\components\QuestionPreview.vue:60` — `duplicate-implementation`
   - 源码：`<button v-else type="button" class="qm-qb-reveal" @click="revealed = true">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
164. `src\components\QuizSetupDialog.vue:75` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
165. `src\components\QuizSetupDialog.vue:75` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
166. `src\components\QuizSetupDialog.vue:94` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
167. `src\components\QuizSetupDialog.vue:108` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
168. `src\components\QuizSetupDialog.vue:108` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
169. `src\components\QuizSetupDialog.vue:128` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
170. `src\components\QuizSetupDialog.vue:128` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
171. `src\components\SettingsDialog.vue:86` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
172. `src\components\SettingsDialog.vue:86` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
173. `src\components\SettingsDialog.vue:104` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
174. `src\components\SettingsDialog.vue:104` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
175. `src\components\SettingsDialog.vue:132` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
176. `src\components\SettingsDialog.vue:132` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
177. `src\components\SettingsDialog.vue:153` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
178. `src\components\SettingsDialog.vue:153` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
179. `src\components\ToastStack.vue:32` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
180. `src\components\ToastStack.vue:32` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
181. `src\components\ToastStack.vue:38` — `native-button`
   - 源码：`<button type="button" class="qm-toast-close" aria-label="关闭提示" @click="removeToast(toast.id)">×</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
182. `src\components\ToastStack.vue:38` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-toast-close" aria-label="关闭提示" @click="removeToast(toast.id)">×</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
183. `src\components\TopBar.vue:103` — `native-button`
   - 源码：`<button type="button" class="qm-brand" aria-label="回到知识库列表" @click="emit('home')">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
184. `src\components\TopBar.vue:103` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-brand" aria-label="回到知识库列表" @click="emit('home')">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
185. `src\components\TopBar.vue:109` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
186. `src\components\TopBar.vue:109` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
187. `src\components\TopBar.vue:122` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
188. `src\components\TopBar.vue:122` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
189. `src\components\TopBar.vue:157` — `native-button`
   - 源码：`<button type="button" role="menuitem" class="qm-usermenu-item" @click="openTrash">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
190. `src\components\TopBar.vue:157` — `duplicate-implementation`
   - 源码：`<button type="button" role="menuitem" class="qm-usermenu-item" @click="openTrash">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
191. `src\components\TopBar.vue:165` — `native-button`
   - 源码：`<button type="button" role="menuitem" class="qm-usermenu-item" @click="openSettings">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
192. `src\components\TopBar.vue:165` — `duplicate-implementation`
   - 源码：`<button type="button" role="menuitem" class="qm-usermenu-item" @click="openSettings">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
193. `src\components\TopBar.vue:174` — `native-button`
   - 源码：`<button type="button" role="menuitem" class="qm-usermenu-item" @click="signOut">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
194. `src\components\TopBar.vue:174` — `duplicate-implementation`
   - 源码：`<button type="button" role="menuitem" class="qm-usermenu-item" @click="signOut">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
195. `src\components\TrashDrawer.vue:137` — `native-button`
   - 源码：`<button type="button" class="qm-mini" :disabled="busyId !== null" @click="onRestore(doc)">恢复</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
196. `src\components\TrashDrawer.vue:137` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini" :disabled="busyId !== null" @click="onRestore(doc)">恢复</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
197. `src\components\TrashDrawer.vue:138` — `native-button`
   - 源码：`<button type="button" class="qm-mini danger" :disabled="busyId !== null" @click="onPurge(doc)">彻底删除</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
198. `src\components\TrashDrawer.vue:138` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini danger" :disabled="busyId !== null" @click="onPurge(doc)">彻底删除</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
199. `src\components\WorkDetail.vue:42` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
200. `src\components\WorkDetail.vue:42` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
201. `src\components\WorkDialog.vue:64` — `native-input-text`
   - 源码：`<label>篇名<input v-model.trim="draft.title" required maxlength="255" class="qm-input" /></label>`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
202. `src\components\WorkDialog.vue:67` — `native-input-text`
   - 源码：`<input v-model="draft.kind" class="qm-input" placeholder="类型，如诗、散文、论文" aria-label="作品类型" maxlength="64" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
203. `src\components\WorkDialog.vue:68` — `native-input-text`
   - 源码：`<input v-model="tags" class="qm-input" aria-label="标签" placeholder="标签，用逗号分隔" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
204. `src\components\WorkDialog.vue:84` — `native-input-text`
   - 源码：`<input v-model="draft.texts[index].label" class="qm-input" aria-label="版本名" placeholder="版本名（可选）" maxlength="191" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
205. `src\components\WorkDialog.vue:85` — `native-input-text`
   - 源码：`<input v-model="draft.texts[index].source" class="qm-input" aria-label="文本出处" placeholder="文本出处" maxlength="512" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
206. `src\components\WorkList.vue:214` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
207. `src\components\WorkList.vue:226` — `native-input-text`
   - 源码：`<input v-model="filters.kind" class="qm-input" placeholder="如：五言绝句、散文、论文" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
208. `src\components\WorkList.vue:230` — `native-input-text`
   - 源码：`<input v-model="filters.tag" class="qm-input" placeholder="如：唐代、校注" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
209. `src\components\WorkList.vue:262` — `native-button`
   - 源码：`<button type="button" aria-label="移除筛选" @click="clearChip(chip.key)">×</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
210. `src\components\WorkList.vue:262` — `duplicate-implementation`
   - 源码：`<button type="button" aria-label="移除筛选" @click="clearChip(chip.key)">×</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
211. `src\components\WorkList.vue:296` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
212. `src\components\WorkList.vue:296` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
213. `src\components\WorkList.vue:315` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
214. `src\components\WorkList.vue:315` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
215. `src\components\WorkList.vue:325` — `native-button`
   - 源码：`<button type="button" class="qm-table-title-btn" @click="emit('open', w.id)">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
216. `src\components\WorkList.vue:325` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-table-title-btn" @click="emit('open', w.id)">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
217. `src\components\WorkList.vue:342` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
218. `src\components\WorkList.vue:342` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
219. `src\components\WorkList.vue:354` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
220. `src\components\WorkList.vue:354` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
221. `src\components\WorkPicker.vue:47` — `native-input-text`
   - 源码：`<input v-model="filters.keyword" class="qm-input" aria-label="搜索篇名" placeholder="搜索篇名" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
222. `src\components\WorkTrashDrawer.vue:180` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
223. `src\components\WorkTrashDrawer.vue:180` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
224. `src\components\WorkTrashDrawer.vue:205` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
225. `src\components\WorkTrashDrawer.vue:205` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
226. `src\components\WorkTrashDrawer.vue:221` — `native-button`
   - 源码：`<button type="button" class="qm-mini" :disabled="busy" @click="runAction('restore', [w.id], w.title)">恢复</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
227. `src\components\WorkTrashDrawer.vue:221` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini" :disabled="busy" @click="runAction('restore', [w.id], w.title)">恢复</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
228. `src\components\WorkTrashDrawer.vue:222` — `native-button`
   - 源码：`<button type="button" class="qm-mini danger" :disabled="busy" @click="runAction('purge', [w.id], w.title)">彻底删除</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
229. `src\components\WorkTrashDrawer.vue:222` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini danger" :disabled="busy" @click="runAction('purge', [w.id], w.title)">彻底删除</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
230. `src\utils\markdown.ts:105` — `native-button`
   - 源码：`'<button class="qm-code-copy" type="button">复制</button>' +`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
231. `src\utils\markdown.ts:105` — `duplicate-implementation`
   - 源码：`'<button class="qm-code-copy" type="button">复制</button>' +`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
232. `src\views\AuthView.vue:58` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
233. `src\views\AuthView.vue:69` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
234. `src\views\AuthView.vue:80` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
235. `src\views\BooksView.vue:574` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
236. `src\views\BooksView.vue:574` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
237. `src\views\BooksView.vue:581` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
238. `src\views\BooksView.vue:581` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
239. `src\views\BooksView.vue:588` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
240. `src\views\BooksView.vue:588` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
241. `src\views\BooksView.vue:654` — `native-button`
   - 源码：`<button type="button" class="qm-side-add" title="新建专题书架" @click="openCreateShelfDialog">＋</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
242. `src\views\BooksView.vue:654` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-side-add" title="新建专题书架" @click="openCreateShelfDialog">＋</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
243. `src\views\BooksView.vue:681` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
244. `src\views\BooksView.vue:681` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
245. `src\views\BooksView.vue:717` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
246. `src\views\BooksView.vue:717` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
247. `src\views\BooksView.vue:723` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
248. `src\views\BooksView.vue:723` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
249. `src\views\BooksView.vue:765` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
250. `src\views\BooksView.vue:777` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
251. `src\views\BooksView.vue:777` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
252. `src\views\BooksView.vue:813` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'updated_at' }" @click="setSort('updated_at')">最近</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
253. `src\views\BooksView.vue:813` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'updated_at' }" @click="setSort('updated_at')">最近</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
254. `src\views\BooksView.vue:814` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'title_sort' }" @click="setSort('title_sort')">书名</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
255. `src\views\BooksView.vue:814` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'title_sort' }" @click="setSort('title_sort')">书名</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
256. `src\views\BooksView.vue:815` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'author_sort' }" @click="setSort('author_sort')">署名</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
257. `src\views\BooksView.vue:815` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'author_sort' }" @click="setSort('author_sort')">署名</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
258. `src\views\BooksView.vue:816` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'rating' }" @click="setSort('rating')">评分</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
259. `src\views\BooksView.vue:816` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filters.sortBy === 'rating' }" @click="setSort('rating')">评分</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
260. `src\views\BooksView.vue:876` — `native-button`
   - 源码：`<button type="button" class="qm-link-btn" @click="books.setScope('reading')">查看全部 →</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
261. `src\views\BooksView.vue:876` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-link-btn" @click="books.setScope('reading')">查看全部 →</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
262. `src\views\BooksView.vue:908` — `native-button`
   - 源码：`<button type="button" class="qm-link-btn" @click="openCreateShelfDialog">＋ 新建专题</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
263. `src\views\BooksView.vue:908` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-link-btn" @click="openCreateShelfDialog">＋ 新建专题</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
264. `src\views\BooksView.vue:949` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
265. `src\views\BooksView.vue:980` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
266. `src\views\BooksView.vue:994` — `native-button`
   - 源码：`<button type="button" class="qm-table-title-btn" @click="books.openDrawer(b.id)">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
267. `src\views\BooksView.vue:994` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-table-title-btn" @click="books.openDrawer(b.id)">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
268. `src\views\BooksView.vue:1030` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
269. `src\views\BooksView.vue:1131` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
270. `src\views\BooksView.vue:1131` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
271. `src\views\BooksView.vue:1142` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
272. `src\views\BooksView.vue:1142` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
273. `src\views\LibraryView.vue:926` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: mode === 'live' }" :aria-pressed="mode === 'live'" @click="mode = 'live'"><span class="qm-hide-mobil`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
274. `src\views\LibraryView.vue:926` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: mode === 'live' }" :aria-pressed="mode === 'live'" @click="mode = 'live'"><span class="qm-hide-mobil`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
275. `src\views\LibraryView.vue:927` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: mode === 'source' }" :aria-pressed="mode === 'source'" @click="mode = 'source'"><span class="qm-hide`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
276. `src\views\LibraryView.vue:927` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: mode === 'source' }" :aria-pressed="mode === 'source'" @click="mode = 'source'"><span class="qm-hide`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
277. `src\views\LibraryView.vue:928` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: mode === 'read' }" :aria-pressed="mode === 'read'" @click="mode = 'read'"><span class="qm-hide-mobil`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
278. `src\views\LibraryView.vue:928` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: mode === 'read' }" :aria-pressed="mode === 'read'" @click="mode = 'read'"><span class="qm-hide-mobil`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
279. `src\views\LibraryView.vue:950` — `native-input-text`
   - 源码：`<input ref="fileInput" type="file" accept=".md" multiple class="qm-sr-only" aria-label="选择 Markdown 文件" @change="onFileChange($event, 'files')" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
280. `src\views\LibraryView.vue:951` — `native-input-text`
   - 源码：`<input ref="folderInput" type="file" multiple class="qm-sr-only" aria-label="选择笔记文件夹" @change="onFileChange($event, 'folder')" />`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
281. `src\views\LibraryView.vue:1005` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
282. `src\views\LibraryView.vue:1005` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
283. `src\views\LibraryView.vue:1013` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
284. `src\views\LibraryView.vue:1013` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
285. `src\views\QuestionBankView.vue:513` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filter.type === null }" @click="bank.setType(null)">全部</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
286. `src\views\QuestionBankView.vue:513` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filter.type === null }" @click="bank.setType(null)">全部</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
287. `src\views\QuestionBankView.vue:514` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filter.type === 'single_choice' }" @click="bank.setType('single_choice')">单选</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
288. `src\views\QuestionBankView.vue:514` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filter.type === 'single_choice' }" @click="bank.setType('single_choice')">单选</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
289. `src\views\QuestionBankView.vue:515` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filter.type === 'short_answer' }" @click="bank.setType('short_answer')">简答</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
290. `src\views\QuestionBankView.vue:515` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filter.type === 'short_answer' }" @click="bank.setType('short_answer')">简答</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
291. `src\views\QuestionBankView.vue:516` — `native-button`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filter.type === 'concept_derivation' }" @click="bank.setType('concept_derivation')">概念/推导</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
292. `src\views\QuestionBankView.vue:516` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-seg-item" :class="{ active: filter.type === 'concept_derivation' }" @click="bank.setType('concept_derivation')">概念/推导</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
293. `src\views\QuestionBankView.vue:518` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
294. `src\views\QuestionBankView.vue:518` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
295. `src\views\QuestionBankView.vue:531` — `native-input-text`
   - 源码：`<input`
   - 提示：→ form/input.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
296. `src\views\QuestionBankView.vue:560` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
297. `src\views\QuestionBankView.vue:560` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
298. `src\views\QuestionBankView.vue:594` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
299. `src\views\QuestionBankView.vue:594` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
300. `src\views\QuestionBankView.vue:608` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
301. `src\views\QuestionBankView.vue:608` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
302. `src\views\QuestionBankView.vue:622` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
303. `src\views\QuestionBankView.vue:622` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
304. `src\views\QuestionBankView.vue:691` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
305. `src\views\QuestionBankView.vue:691` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
306. `src\views\QuestionBankView.vue:704` — `native-button`
   - 源码：`<button type="button" class="qm-qb-step" aria-label="降低重要性" @click="bump(-1)">−</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
307. `src\views\QuestionBankView.vue:704` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-qb-step" aria-label="降低重要性" @click="bump(-1)">−</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
308. `src\views\QuestionBankView.vue:706` — `native-button`
   - 源码：`<button type="button" class="qm-qb-step" aria-label="提高重要性" @click="bump(1)">＋</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
309. `src\views\QuestionBankView.vue:706` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-qb-step" aria-label="提高重要性" @click="bump(1)">＋</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
310. `src\views\QuestionBankView.vue:708` — `native-button`
   - 源码：`<button type="button" class="qm-mini" @click="openEdit">编辑</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
311. `src\views\QuestionBankView.vue:708` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini" @click="openEdit">编辑</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
312. `src\views\QuestionBankView.vue:709` — `native-button`
   - 源码：`<button type="button" class="qm-mini danger" @click="removeCurrent">删除</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
313. `src\views\QuestionBankView.vue:709` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini danger" @click="removeCurrent">删除</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
314. `src\views\QuestionBankView.vue:721` — `native-button`
   - 源码：`<button v-if="!quizActive" type="button" class="qm-qb-back" aria-label="返回题目列表" @click="mobilePane = 'list'">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
315. `src\views\QuestionBankView.vue:721` — `duplicate-implementation`
   - 源码：`<button v-if="!quizActive" type="button" class="qm-qb-back" aria-label="返回题目列表" @click="mobilePane = 'list'">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
316. `src\views\QuestionBankView.vue:733` — `native-button`
   - 源码：`<button type="button" class="qm-mini" @click="emit('open-trash')">去回收站恢复原文</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
317. `src\views\QuestionBankView.vue:733` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini" @click="emit('open-trash')">去回收站恢复原文</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
318. `src\views\QuestionBankView.vue:734` — `native-button`
   - 源码：`<button type="button" class="qm-mini danger" @click="removeCurrent">删除题目</button>`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
319. `src\views\QuestionBankView.vue:734` — `duplicate-implementation`
   - 源码：`<button type="button" class="qm-mini danger" @click="removeCurrent">删除题目</button>`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
320. `src\views\QuestionBankView.vue:739` — `native-button`
   - 源码：`<button`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
321. `src\views\QuestionBankView.vue:739` — `duplicate-implementation`
   - 源码：`<button`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
322. `src\views\QuestionBankView.vue:767` — `native-button`
   - 源码：`<button v-else type="button" class="qm-qb-reveal" @click="toggleAnswer">`
   - 提示：→ general/button.md（须按判据 E 对照契约逐维判定；已有封装不自动合规）
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
323. `src\views\QuestionBankView.vue:767` — `duplicate-implementation`
   - 源码：`<button v-else type="button" class="qm-qb-reveal" @click="toggleAnswer">`
   - 提示：疑似已有「Button」实现，对照 general/button.md（general）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认

### form（63）

1. `src\components\AuthorDialog.vue:32` — `duplicate-implementation`
   - 源码：`<label>姓名<input v-model.trim="draft.name" class="qm-input" maxlength="191" required /></label>`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
2. `src\components\AuthorDialog.vue:33` — `duplicate-implementation`
   - 源码：`<label>别名<input v-model="draft.aliases" class="qm-input" maxlength="512" /></label>`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
3. `src\components\AuthorDialog.vue:34` — `duplicate-implementation`
   - 源码：`<label>生卒信息<input v-model="draft.lifespan" class="qm-input" maxlength="128" /></label>`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
4. `src\components\AuthorList.vue:97` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
5. `src\components\AuthorPicker.vue:52` — `duplicate-implementation`
   - 源码：`<input v-model="keyword" class="qm-input" aria-label="搜索作者" placeholder="输入姓名或别名添加署名" maxlength="191" :disabled="creating" @keydown.enter.prevent />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
6. `src\components\AuthorPicker.vue:61` — `duplicate-implementation`
   - 源码：`<input v-model="lifespan" class="qm-input" aria-label="新作者生卒" placeholder="生卒信息（同名时用于区分）" maxlength="128" @keydown.enter.prevent />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
7. `src\components\BookChapterImportDialog.vue:97` — `duplicate-implementation`
   - 源码：`const input = event.target as HTMLInputElement`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
8. `src\components\BookChapterImportDialog.vue:140` — `duplicate-implementation`
   - 源码：`<input type="file" accept=".txt,.md,.markdown,text/plain,text/markdown" hidden @change="onFileSelected" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
9. `src\components\BookDialog.vue:387` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
10. `src\components\BookDialog.vue:437` — `duplicate-implementation`
   - 源码：`<input v-model="tagsText" class="qm-input" placeholder="如：计算机, 经典, 工具书" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
11. `src\components\BookDialog.vue:452` — `duplicate-implementation`
   - 源码：`<input v-model="editionStatement" class="qm-input" placeholder="如：中华书局点校本" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
12. `src\components\BookDialog.vue:457` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
13. `src\components\BookDialog.vue:467` — `duplicate-implementation`
   - 源码：`<input v-model="editionDownloadNote" class="qm-input" placeholder="如：提取码 abcd" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
14. `src\components\BookDialog.vue:471` — `duplicate-implementation`
   - 源码：`<input v-model="editionIsbn13" class="qm-input" placeholder="978..." />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
15. `src\components\BookDialog.vue:477` — `duplicate-implementation`
   - 源码：`<input v-model="editionPublisher" class="qm-input" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
16. `src\components\BookDialog.vue:481` — `duplicate-implementation`
   - 源码：`<input v-model="editionPubDate" class="qm-input" placeholder="如：2023-05" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
17. `src\components\BookDialog.vue:495` — `duplicate-implementation`
   - 源码：`<input v-model="subtitle" class="qm-input" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
18. `src\components\BookDialog.vue:499` — `duplicate-implementation`
   - 源码：`<input v-model="originalTitle" class="qm-input" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
19. `src\components\BookDialog.vue:505` — `duplicate-implementation`
   - 源码：`<input v-model="language" class="qm-input" placeholder="中文 / 文言 / English" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
20. `src\components\BookDialog.vue:509` — `duplicate-implementation`
   - 源码：`<input v-model="series" class="qm-input" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
21. `src\components\BookDialog.vue:513` — `duplicate-implementation`
   - 源码：`<input v-model="seriesIndex" class="qm-input" placeholder="如 1 或 2.5" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
22. `src\components\BookDialog.vue:519` — `duplicate-implementation`
   - 源码：`<input v-model="startedAt" class="qm-input" placeholder="YYYY-MM-DD" maxlength="10" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
23. `src\components\BookDialog.vue:523` — `duplicate-implementation`
   - 源码：`<input v-model="finishedAt" class="qm-input" placeholder="YYYY-MM-DD" maxlength="10" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
24. `src\components\BookDialog.vue:528` — `duplicate-implementation`
   - 源码：`<input v-model="coverUrl" class="qm-input" placeholder="https://..." />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
25. `src\components\BookEditionDialog.vue:136` — `duplicate-implementation`
   - 源码：`<input v-model="editionStatement" class="qm-input" placeholder="如：第 3 版 / 精装版" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
26. `src\components\BookEditionDialog.vue:142` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
27. `src\components\BookEditionDialog.vue:153` — `duplicate-implementation`
   - 源码：`<input v-model="downloadNote" class="qm-input" placeholder="如：提取码 1234 / 无水印版" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
28. `src\components\BookEditionDialog.vue:159` — `duplicate-implementation`
   - 源码：`<input v-model="publisher" class="qm-input" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
29. `src\components\BookEditionDialog.vue:163` — `duplicate-implementation`
   - 源码：`<input v-model="pubDate" class="qm-input" placeholder="如：2024-01" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
30. `src\components\BookEditionDialog.vue:170` — `duplicate-implementation`
   - 源码：`<input v-model="isbn13" class="qm-input" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
31. `src\components\BookEditionDialog.vue:174` — `duplicate-implementation`
   - 源码：`<input v-model="isbn10" class="qm-input" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
32. `src\components\BookEditionDialog.vue:178` — `duplicate-implementation`
   - 源码：`<input v-model="pageCount" class="qm-input" placeholder="如：420" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
33. `src\components\BookReaderView.vue:443` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
34. `src\components\BookShelfDialog.vue:98` — `duplicate-implementation`
   - 源码：`<input ref="nameRef" v-model="name" class="qm-input" maxlength="128" placeholder="如：明清史料" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
35. `src\components\CategoryDialog.vue:69` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
36. `src\components\DocumentDialog.vue:168` — `duplicate-implementation`
   - 源码：`<input ref="titleRef" v-model="titleValue" class="qm-input" maxlength="200" aria-label="文档标题" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
37. `src\components\OutlinePanel.vue:208` — `duplicate-implementation`
   - 源码：`<input v-model="query" type="search" placeholder="筛选章节…" aria-label="筛选章节" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
38. `src\components\QmRelationPicker.vue:285` — `duplicate-implementation`
   - 源码：`<input v-model="query" class="qm-input qm-rp-search" type="text" spellcheck="false" placeholder="搜索文档标题" aria-label="搜索文档标题" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
39. `src\components\QmSelect.vue:186` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
40. `src\components\QmTreeSelect.vue:339` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
41. `src\components\QuestionDialog.vue:405` — `duplicate-implementation`
   - 源码：`<input v-model="option.content" class="qm-input" :aria-label="`选项 ${option.key}`" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
42. `src\components\QuizSetupDialog.vue:94` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
43. `src\components\WorkDialog.vue:64` — `duplicate-implementation`
   - 源码：`<label>篇名<input v-model.trim="draft.title" required maxlength="255" class="qm-input" /></label>`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
44. `src\components\WorkDialog.vue:67` — `duplicate-implementation`
   - 源码：`<input v-model="draft.kind" class="qm-input" placeholder="类型，如诗、散文、论文" aria-label="作品类型" maxlength="64" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
45. `src\components\WorkDialog.vue:68` — `duplicate-implementation`
   - 源码：`<input v-model="tags" class="qm-input" aria-label="标签" placeholder="标签，用逗号分隔" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
46. `src\components\WorkDialog.vue:84` — `duplicate-implementation`
   - 源码：`<input v-model="draft.texts[index].label" class="qm-input" aria-label="版本名" placeholder="版本名（可选）" maxlength="191" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
47. `src\components\WorkDialog.vue:85` — `duplicate-implementation`
   - 源码：`<input v-model="draft.texts[index].source" class="qm-input" aria-label="文本出处" placeholder="文本出处" maxlength="512" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
48. `src\components\WorkList.vue:214` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
49. `src\components\WorkList.vue:226` — `duplicate-implementation`
   - 源码：`<input v-model="filters.kind" class="qm-input" placeholder="如：五言绝句、散文、论文" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
50. `src\components\WorkList.vue:230` — `duplicate-implementation`
   - 源码：`<input v-model="filters.tag" class="qm-input" placeholder="如：唐代、校注" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
51. `src\components\WorkPicker.vue:47` — `duplicate-implementation`
   - 源码：`<input v-model="filters.keyword" class="qm-input" aria-label="搜索篇名" placeholder="搜索篇名" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
52. `src\composables\useQuestionBank.ts:177` — `duplicate-implementation`
   - 源码：`async function select(id: number | null, force = false): Promise<void> {`
   - 提示：疑似已有「Select」实现，对照 form/select.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
53. `src\views\AuthView.vue:58` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
54. `src\views\AuthView.vue:69` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
55. `src\views\AuthView.vue:80` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
56. `src\views\BooksView.vue:765` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
57. `src\views\BooksView.vue:949` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
58. `src\views\BooksView.vue:980` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
59. `src\views\BooksView.vue:1030` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
60. `src\views\LibraryView.vue:721` — `duplicate-implementation`
   - 源码：`const input = event.target as HTMLInputElement`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
61. `src\views\LibraryView.vue:950` — `duplicate-implementation`
   - 源码：`<input ref="fileInput" type="file" accept=".md" multiple class="qm-sr-only" aria-label="选择 Markdown 文件" @change="onFileChange($event, 'files')" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
62. `src\views\LibraryView.vue:951` — `duplicate-implementation`
   - 源码：`<input ref="folderInput" type="file" multiple class="qm-sr-only" aria-label="选择笔记文件夹" @change="onFileChange($event, 'folder')" />`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
63. `src\views\QuestionBankView.vue:531` — `duplicate-implementation`
   - 源码：`<input`
   - 提示：疑似已有「Input」实现，对照 form/input.md（form）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认

### navigation（1）

1. `src\App.vue:137` — `duplicate-implementation`
   - 源码：`<TopBar`
   - 提示：疑似已有「TopBar」实现，对照 navigation/top-bar.md（navigation）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认

### overlays（13）

1. `src\components\BookReaderView.vue:357` — `native-title`
   - 源码：`title="切换章节目录"`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
2. `src\components\ConfirmDialog.vue:13` — `raw-confirm`
   - 源码：`function confirm(): void {`
   - 提示：→ 可撤销 Toast 或 Confirm Dialog
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
3. `src\components\DocumentEditor.vue:1130` — `native-title`
   - 源码：`<button type="button" class="qm-fmt-btn" title="二级标题" @click="insertSnippet('h2')">H2</button>`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
4. `src\components\DocumentEditor.vue:1131` — `native-title`
   - 源码：`<button type="button" class="qm-fmt-btn" title="三级标题" @click="insertSnippet('h3')">H3</button>`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
5. `src\components\DocumentEditor.vue:1132` — `native-title`
   - 源码：`<button type="button" class="qm-fmt-btn" title="加粗" @click="insertSnippet('bold')">B</button>`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
6. `src\components\DocumentEditor.vue:1133` — `native-title`
   - 源码：`<button type="button" class="qm-fmt-btn" title="斜体" @click="insertSnippet('italic')">I</button>`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
7. `src\components\DocumentEditor.vue:1134` — `native-title`
   - 源码：`<button type="button" class="qm-fmt-btn" title="行内代码" @click="insertSnippet('code')">`</button>`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
8. `src\components\DocumentEditor.vue:1135` — `native-title`
   - 源码：`<button type="button" class="qm-fmt-btn" title="代码块" @click="insertSnippet('codeblock')">{ }</button>`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
9. `src\components\DocumentEditor.vue:1137` — `native-title`
   - 源码：`<button type="button" class="qm-fmt-btn" title="引用块" @click="insertSnippet('quote')">&gt;</button>`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
10. `src\components\DocumentEditor.vue:1138` — `native-title`
   - 源码：`<button type="button" class="qm-fmt-btn" title="任务项" @click="insertSnippet('task')">[ ]</button>`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
11. `src\components\DocumentEditor.vue:1139` — `native-title`
   - 源码：`<button type="button" class="qm-fmt-btn" title="公式块" @click="insertSnippet('math')">∑</button>`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
12. `src\views\BooksView.vue:654` — `native-title`
   - 源码：`<button type="button" class="qm-side-add" title="新建专题书架" @click="openCreateShelfDialog">＋</button>`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认
13. `src\views\BooksView.vue:684` — `native-title`
   - 源码：`title="编辑专题"`
   - 提示：→ 统一样式 Tooltip
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认

### feedback（1）

1. `src\composables\useToast.ts:63` — `duplicate-implementation`
   - 源码：`const toast = toasts.find((item) => item.id === id)`
   - 提示：疑似已有「Toast」实现，对照 feedback/toast.md（feedback）确认规范
   - 判定：[ ] 真问题　[ ] 误报　[ ] 需人工确认

### data-display（0）

（无命中）

### domain（0）

（无命中）

## 二、语义判据复核（脚本无法判定，必须逐项核对）

### A. 依赖契约

- [ ] 组合组件（TopBar / CollapsibleSidebar / ModalDialog / Drawer / Popover）是否内联了 Button/Input/Select/Tag 的样式实现，而非 import 或插槽复用？
- [ ] 是否存在与索引同名但自行实现的组件（duplicate-implementation 命中需逐条确认是否为同一职责）？
- [ ] 原子组件是否分布在多个平行实现中（同一按钮/输入框出现两套以上样式定义）？

### B. 变体选择

- [ ] 取消按钮是否为 secondary，不可逆确认是否为 danger？
- [ ] 纯计数是否误用 Tag（应使用内联 tabular-nums 徽标）？
- [ ] 选项 <= 4 是否被藏进下拉而非 Segmented Control 平铺？
- [ ] 原生 <select>/checkbox/radio/date/range 是否已有对应自定义组件却仍裸写？

### C. 弹层选型

- [ ] 单字段或可逆操作是否误用 Modal（应为 Popover 或 直接执行 + Undo Toast）？
- [ ] 多字段长表单是否误用 Popover（应为 Drawer）？
- [ ] 需要对照主画布的任务是否用了阻断式 Modal（应为 Drawer / Floating Panel / Inspector）？
- [ ] 是否存在 Modal 嵌套 Modal，或 Drawer 内再弹 Modal？

### D. 规范复用

- [ ] 是否硬编码色值代替语义 Token（--accent / --bg-elevated 等）？
- [ ] 毛玻璃材质是否侵入内容层或出现玻璃叠玻璃？
- [ ] 是否缺少 prefers-reduced-motion / prefers-reduced-transparency 降级？
- [ ] 弹层是否 Teleport 到 body，焦点是否打开移入、关闭归还？
- [ ] 高危确认默认焦点是否在安全侧，文案是否说明具体后果？

### E. 组件契约合规（项目自带自定义组件逐个核对）

- [ ] 定位每个 duplicate-implementation 命中及原生控件上游封装的项目自定义组件实现。
- [ ] 色彩：是否只用语义 Token 结构且不硬编码色值？（具体色值/品牌色/明暗配色可跟项目绑定，不算偏差）
- [ ] 字体：字号阶梯、字重层级、等宽数字 tabular-nums 是否与 skill 一致？（字体族与正文字号可项目化）
- [ ] 几何：尺寸档、圆角公式、44px 热区、间距节奏是否与 skill 一致？（此项不可项目化）
- [ ] 状态：hover / focus-visible / active / disabled / loading 是否齐全，加载态是否锁定宽度？（不可项目化）
- [ ] 交互与无障碍：键盘行为、aria-label、焦点闭环是否齐备，是否禁用原生 title？（不可项目化）
- [ ] 动效：曲线与时档、prefers-reduced-motion 降级是否一致？（不可项目化）
- [ ] 选型与变体：语义选择边界是否符合（取消=secondary、不可逆=danger 等）？（不可项目化）
- [ ] 判定：仅当偏差全部落在「色彩具体值 / 字体族 / 正文字号」三项可项目化维度时才判合规，其余任一维偏差即不合规。

## 三、结论与证据

## 审查结论（逐条填写，禁止空泛结论）

- **[轴或判据名称]**（证据来源：源码 / 未检查）
  - **覆盖范围**：涉及的文件、行号或状态
  - **发现与依据**：具体问题，引用命中行或样式定义
  - **已改项 / 推荐动作**：最小精准改动（标注保留项）
  - **未检查限制**：因无运行授权或缺少截图而无法确认的部分

## 停止准则

- 审查只读，不修改目标项目；修复须另起一轮并获授权。
- 无运行授权时不宣称已验证渲染、字体加载或响应式表现。
- 未命中的判据不等于通过，须标注「未检查」而非默认合规。
