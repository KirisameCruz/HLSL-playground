# HLSL 网页练习场 (`hlsl-playground.html`) 开发交接文档

> **用途**：将压缩包内全部文件解压到工作区交给家里的 Antigravity (AGY)，即可无缝延续当前最新架构、美术资产与教学进度继续学习或开发。  
> **线上地址**：https://shader.drunk-with-kirisame.xyz  
> **终极目标**：打造一个单文件离线友好、兼顾桌面与手机端的 WebGL / HLSL 实时学习与创作工作台，支持《绝区零》（纯 NPR）与《少女前线 2》（NPR + PBR 混合）风格角色模型的多材质、多 Pass 卡通渲染实验。

---

## 一、文件与部署概览

- **核心单文件**：`hlsl-playground.html`（`444,167 B`，内联 JS `347,744` 字符，零构建工具，离线友好）
- **角色测试模型**：`assets/ellen-bust.glb`（`834,292 B`，`10,986` 三角面，已裁剪为胸像并校准 `+Z` 朝向，含 7 个规范材质槽：`Face / Eyes / Brows / Hair / Headpiece / Skin / Clothes`；内置 1024×1024 JPEG 贴图。*注：原模型 `爱莲/艾莲.pmx`（作者观海子 / miHoYo）readme 标注「请勿二次配布」，仅作个人学习测试，如需限制公开访问可在服务器 Caddy 配基础认证。*）
- **一键部署脚本**：`deploy.js`（Node.js 零依赖，已升级 `syncFileAtomic`：自动校验 `hlsl-playground.html` 内联 `<script>` 语法 → gzip 压缩 → 分片重试上传 → SHA256 逐字节校验 → 原子 `mv` 替换 `/var/www/shader/index.html`，并自动同步 `assets/` 下所有文件到 `/var/www/shader/assets/`，远程 SHA256 一致则自动跳过；**兼容公司 `~/.ssh/oci_sillytavern_ed25519` 与家里 `~/.ssh/oci_sillytavern_arm_ed25519` 私钥**）
- **学习笔记**：`hlsl-study-notes.md`（已更新至第 2 章 `2.1 ~ 2.4` 与多 Pass / `Properties` 进度）
- **哈基米 3D 方向指示器资产链（`hajimi_plushie/`）**：Blockbench 工程、Python 生成/烘焙与注入脚本（锚点 `/*__HAJIMI_GIZMO_BUNDLE_START__*/.../*__HAJIMI_GIZMO_BUNDLE_END__*/`）
- **线上托管环境**：
  - **服务器**：Oracle Cloud ARM (`ubuntu@168.110.44.212`)
  - **Web 服务**：Caddy (`/etc/caddy/Caddyfile`)，静态根目录 `/var/www/shader/`（注意 Caddy 默认未配 `no-cache`，每次 `node deploy.js` 上线后建议在浏览器按 `Ctrl + F5` 强刷）

---

## 二、已完成的核心功能与近期重大改版（2026-12-18）

### 1. 动态多 Pass 引擎（彻底取代写死的描边与 Pass 2）
- **零黑盒代码优先**：移除了以前写死的 `描边控制` 面板、`Outline` 滑块与固定 3 Tab；所有特效（主着色、背面挤出描边、眼透、X-Ray 轮廓、叠加层等）现在全部平等作为 `slot.passes[]` 中的一个动态 Pass。
- **编辑器顶栏单行「Pass 子菜单」（`#editorPassBar` + `#passMenuDropdown`）**：
  - 左侧附带槽位快速切换下拉 `#editorSlotSelect`，右侧一颗永不换行的 Pass 胶囊按钮（如 `P2 · 眼透 (Stencil) (2) ▾`）；
  - 展开子菜单可对任意 Pass 执行：**👁 实时开关 / ✎ 重命名 / ↑↓ 调整渲染顺序 / ✕ 删除 / 全槽同步**，点 **`＋ 新增 Pass`** 提供 5 套纯代码起步模板（空白片元 / 背面描边 `VertShader` / 屏幕等宽同色描边 / 二次元眼透 `Stencil` / X-Ray 透视轮廓）。
- **统一管线编译器 `buildPassShaders(hlslCode, passIndex)`**：
  - 自动解析顶部 `Properties { ... }` 与 ShaderLab 渲染状态（`Stencil { Ref; Comp; Pass; Fail; ZFail; }`、`ZTest`、`ZWrite`、`Blend`、`Cull`、`Queue`、`Tags { "Queue"="..." }`）；
  - 同一 Pass 内同时支持可选 `VertShader(worldPos, N, camDist, uv)`（返回 `float3` 世界偏移量，兼容旧 `OutlineVert`）与 `FragShader(uv, N, L, V, time, res)`（兼容旧 `Pass2Frag` / `OutlineFrag`）；
  - `syncPassMeshes()` 动态将 Pass 0 挂载到原网格材质，将 Pass `1..N-1` 挂载到动态同步的 `SkinnedMesh` / `Mesh` 覆盖层上，配合 `dummyHiddenMat` 完美支持单材质 GLB 与多材质数组 PMX 模型；
  - 持久化向后兼容：`exportSlotOverrides()` 导出 `slotPasses` + `defaultSlot` + `defaultPassIndex`，`applyItemShaders()` 同时兼容新格式 `slotPasses` 与旧存档 `slotOverrides / pass2Code / outlineCode`。

### 2. Unity 风格 `Properties { ... }` 解析器 + 0ms 实时调参面板
- **全模式通用（3D 模型 + 2D / 3D SDF）**：
  - `extractProperties(rawCode)` 在函数体前提取 `Range` / `Color` / `Toggle` / `Float` / `Vector`，并用保留 `\n` 的等长空格抹除原文本，保证 WebGL 编译报错行号与编辑器 100% 对齐；
  - 拖动滑块、改色盘或开关时直接更新 GPU Uniform（`pass.mat.uniforms[name]` 或 `createRenderer` 中的 `sdfPropValues`），**0ms 不触发 Shader 重编译**。
- **Blender 风格左侧竖向标签栏（`#mpBlenderRail`）**：
  - `#modelPanel`（默认宽 `288px`，底部支持拖拉高度）左侧升级为类似 Blender 属性面板的竖向图标栏，切换 **`材质槽` / `🎛 参数` / `🖼 贴图槽`**，每个页签独占全高。
- **可拆出独立可拖动浮窗（`#propsFloatWindow`）**：
  - 点击参数面板右上角 **`↗ 独立`**，可将参数面板拆出为可按住标题栏在画布任意拖拽的独立浮窗（点 **`↙ 停靠`** 收回右侧面板）；
  - **`🔗 联动`** 开关可控制是否把同名参数（如 `_OutlineWidth` / `_OutlineColor`）跨全部材质槽同步联动，关闭即可分部位精调；
  - 点击 **`＋`** 弹窗表单可一键向代码顶部插入新 `Properties` 变量；
  - 2D / 3D SDF 模式下自动显示轻量右上角 **`🎛 参数 (N)`** 按钮，复用同一套独立参数浮窗。

### 3. Node Wrangler 变量检视、编辑器优化与模型绑定
- **Node Wrangler `Alt + 点击` 检视**（也支持 `Ctrl+Shift+Click` 或 `👁 检视` 按钮，`Esc` 退出）：不修改编辑器文本，在内存中向对应变量最后一次赋值后（或 `Properties` / 内置输入参数函数体开头）注入 `return float4(...)`，支持 `法线映射 ×0.5+0.5`。
- **编辑器体验修复**：
  - 修复 Monaco 鼠标拖动选中文本时 `#floatTuner` 高度跳变导致的卡顿（`isEditorPointerDown` 锁 + 选区非空隐藏 + `rAF` 触发布局刷新）；
  - 修复 Monaco `float` 补全插入多余样板代码问题（现只补全纯关键字）；
  - 修复 3D SDF 模式下 `resCol.a` 未生效问题（`finalAlpha = alpha * clamp(resCol.a, 0.0, 1.0)`）；
  - 桌面端顶栏重构为 `文件 ▾` 下拉菜单与统一线性导入 SVG 图标。
- **按项目/课程独立绑定模型**：
  - IndexedDB 缓存键按 `preset:<id>` / `work:<id>` 隔离，复制另存自动克隆绑定；
  - 未绑定特殊模型的课程默认使用程序化光滑 **倒角正方体（`BevelCube`）**；`lesson6`、`ch2_2`、`ch2_3` 默认绑定 `assets/ellen-bust.glb`，模型菜单提供 `NPR 测试人物模型` 一键载入；
  - `makeDefaultFaceSDFTexture()` 已升级为 256×256（`flipY = false`）匹配艾莲脸部 UV。

---

## 三、已踩过并修复的关键底层坑（后续修改请务必保留！）

1. **Three.js Stencil 开关与透明度输出**：`WebGLRenderer` 必须开启 `stencil: true`，凡使用模板的材质必须设 `mat.stencilWrite = true`；因开启 `alpha: true`，`Blend Off` 时强制输出 `alpha = 1.0`，开启混合时再输出 `clamp(outCol.a, 0.0, 1.0)`。
2. **`Properties` 类型映射与防报错**：`Float / Int / Toggle` 声明为 GLSL `uniform float`（防止 WebGL ES 中 `int * float` 报类型错误）；`Color / Vector` 对应 `uniform vec4`（`THREE.Vector4`）。
3. **行号零偏移**：`extractProperties` 与 `extractRenderState` 抹除指令时必须用**等长空格替换且保留所有 `\n`**，保证 GLSL 编译错误行号与编辑器完全一致。
4. **Node Wrangler 注入兼容性**：不要用全局 `.xxx` 标量正则替换（会破坏 `vec3.xxx`），`FragShader` / `Pass2Frag` / `OutlineFrag` 均支持检视；`Properties` 变量未在函数体内重新赋值时从 `bodyStart` 直接注入。
5. **SkinnedMesh 与 PMX 多材质兼容**：所有 Pass 覆盖层必须对 `SkinnedMesh` 调用 `.bind(mesh.skeleton, mesh.bindMatrix)`，多材质槽缺失某 index Pass 时使用 `dummyHiddenMat` 占位。
6. **其他已有不变量**：零 `dFdx/dFdy` 导数写法、Vertex Shader 必含 `#include <skinbase_vertex>`、`var modelStudio / orientationGizmo` 防 TDZ、每次改动通过 `node deploy.js` 验证内联 JS 语法与 SHA256 后原子上线。

---

## 四、后续可继续迭代的方向

- [ ] **继续完善第 2 章课程内容**：在正式学习完 `2.2` / `2.3` / `2.4` 后，继续新增《少女前线 2》风格（PBR + NPR 混合）、MatCap、各向异性头发高光、溶解噪波等课程；也可更新 `hlsl-study-notes.md`。
- [ ] **作品库整库 JSON 导入/导出备份**：方便公司与家里之间一键同步「我的作品」与文件夹结构。
- [ ] **Caddy `Cache-Control: no-cache` 配置 & 可选模型保护**：在 `/etc/caddy/Caddyfile` 中为 `index.html` 加 `no-cache` 头免去 `Ctrl+F5`；如有需要可为 `/assets/ellen-bust.glb` 加基础访问控制。
- [ ] **Pass 2 / 多光源辅助**：3D 模型模式下增加辅助补光灯方向控制或实时阴影。
