# HLSL 网页练习场 (`hlsl-playground.html`) 开发交接文档

> **用途**：通过 GitHub 私有仓库在公司与家里两台电脑之间无缝同步，交给 Antigravity (AGY) 即可延续当前最新架构、美术资产与教学进度继续学习或开发。  
> **GitHub 私有仓库**：`https://github.com/KirisameCruz/HLSL-playground.git`（分支 `main`）  
> **线上地址**：https://shader.drunk-with-kirisame.xyz （配套函数库 `/library/` = LUMINA LAB · 流明档案室，独立仓库托管于服务器 `/var/www/shader/library/`）  
> **终极目标**：打造一个单文件离线友好、兼顾桌面与手机端的 WebGL / HLSL 实时学习与创作工作台，支持《绝区零》（纯 NPR）与《少女前线 2》（NPR + PBR 混合）风格角色模型的多材质、多 Pass 卡通渲染实验。

---

## 一、文件、仓库与部署概览

- **核心单文件**：`hlsl-playground.html`（`468,816 B`，内联 JS `361,881` 字符，零构建工具，离线友好）
- **角色测试模型**：`assets/ellen-bust.glb`（`834,292 B`，`10,986` 三角面，已裁剪为胸像并校准 `+Z` 朝向，含 7 个规范材质槽：`Face / Eyes / Brows / Hair / Headpiece / Skin / Clothes`；内置 1024×1024 JPEG 贴图。*注：原模型 `爱莲/艾莲.pmx`（作者观海子 / miHoYo）readme 标注「请勿二次配布」，因此仓库设为 **Private** 且 `.gitignore` 已排除原始 `爱莲/` 目录。*）
- **`.gitignore` 排除项**：`hlsl-functions-guide/`（已有独立仓库）、`ysm-ai-engine/`、`markdownOutput/`、`爱莲/`、`hlsl-playground-home-pack.zip`、`*.local.bak.html`、`*.bak`、`__pycache__/`、`*.pyc`。
- **一键部署与拉取脚本**：`deploy.js`（Node.js 零依赖）：
  - **部署 (`node deploy.js`)**：校验内联 `<script>` 语法 → gzip 压缩 → 分片重试上传 → SHA256 逐字节校验 → **先将远端旧版 `index.html` 备份到 `/var/www/shader_backups/`（滚动保留最近 10 份）** → 原子 `mv` 替换 `/var/www/shader/index.html`，并自动同步 `assets/` 下所有文件（SHA256 一致自动跳过）。兼容公司 `~/.ssh/oci_sillytavern_ed25519` 与家里 `~/.ssh/oci_sillytavern_arm_ed25519` 私钥。
  - **拉取 (`node deploy.js --pull`)**：将服务器 `/var/www/shader/index.html` 拉回本地（覆盖前自动存 `hlsl-playground.local.bak.html` 并校验 SHA256）。
- **学习笔记**：`hlsl-study-notes.md`（已更新至 `2026-12-21`：第 2 章 `2.1 ~ 2.5` + 视差冰裂纹 Step 1.1~1.2 进度）
- **哈基米 3D 方向指示器资产链（`hajimi_plushie/`）**：Blockbench 工程、Python 生成/烘焙与注入脚本（锚点 `/*__HAJIMI_GIZMO_BUNDLE_START__*/.../*__HAJIMI_GIZMO_BUNDLE_END__*/`）
- **线上托管环境**：
  - **服务器**：Oracle Cloud ARM (`ubuntu@168.110.44.212`)
  - **Web 服务**：Caddy (`/etc/caddy/Caddyfile`)，静态根目录 `/var/www/shader/`（Caddy 默认未配 `no-cache`，每次 `node deploy.js` 上线后建议在浏览器按 `Ctrl + F5` 强刷）

### 日常跨电脑同步流程
```powershell
# 开工前（公司 / 家里）
git pull

# 改完提交并上线
git add .
git commit -m "feat: 说明改动内容"
git push
node deploy.js
```
> **注意**：Windows 下若使用 Clash 混合端口代理，Git Credential Manager 的 `.NET ServicePointManager` **不支持 `socks5://`**，需将全局代理设为 `http://127.0.0.1:7897`：
> ```powershell
> git config --global http.proxy http://127.0.0.1:7897
> git config --global https.proxy http://127.0.0.1:7897
> ```

---

## 二、已完成的核心功能与更新日志

### 2026-12-21 更新
1. **内置 `3D 平面 (Plane)` 模型预设**
   - 在 `模型 ▾` 下拉菜单中新增 `#loadPlaneModelBtn`（`3D 平面 (Plane)`），调用 `buildBuiltInPlane()` 创建水平铺于 XZ 平面的 `PlaneGeometry(2, 2)`（世界法线朝 `+Y`，`+U=+X`、`+V=-Z`）。
   - `setupModelFromGroup(rootGroup, animations, viewOpts)` 支持自定义 `floorY`（平面设为 `-0.35`，避免与地面网格 Z-fighting）与默认 45° 菱形俯视角（`camYaw: 0.72, camPitch: 0.78, camDist: 2.65`）；`resetCameraAndTarget()` 与 `handleSaveAsNewWork()` 均已适配 `builtin:plane` 与 `builtinModel: 'plane'`，IndexedDB 缓存支持 `kind: 'builtin_plane'`。
2. **新增第 2 章课件 `ch2_5`：`2.5 视差冰裂纹 (Parallax Ice)`**
   - 默认绑定 `3D 平面 (Plane)`，纯 HLSL 翻译 CMZW *Nodevember Day 3 / Ice* 工作流：
     - 10 个实时 `Properties` 参数（`_ParallaxDepth` / `_CrackScale` / `_CrackWidth` / `_WarpStrength` / `_Decay` / `_BubbleAmt` / `_FrostAmt` / `_Dispersion` / `_DeepColor` / `_CrackColor`）；
     - 无 `sin` 稳定 `Hash22`、`ValueNoise` + 2 层 `Fbm2` 域扭曲、两遍 `3×3` `VoronoiEdge`（真实 `Distance to Edge`）、`VoronoiF1`（双层悬浮冰气泡）；
     - 18 步 `for` 循环视差步进（替代 Blender 5.0 Repeat Zone，含主/细双层裂纹与指数衰减）、R/B 通道微错位色散、表层薄霜、无 `dFdx/dFdy` 有限差分微凹凸法线 + Blinn-Phong 高光 + Fresnel。
3. **独立参数浮窗 `#propsFloatWindow` 体验升级**
   - 默认宽度加宽至 `312px`（修复 flex 高度折叠，内容区自动铺开）；
   - 新增右下角拖拽缩放手柄 `#propsFloatResizeHandle`（`localStorage` 键 `hlsl_playground_props_float_size_v1` 持久化，双击恢复默认尺寸）；
   - **非 hover 自动半透明**（`opacity: 0.44`），悬停 / 聚焦 / 拖拽 / 缩放时丝滑恢复 `1.0` 并高亮青色边框（触屏 `@media (hover: none)` 自动保持 `0.96`）。
4. **左侧栏底部 `LUMINA LAB · 流明档案室` 导航卡（`#libraryNavCard`）**
   - 固定于 `.sidebar-footer` 正上方，跳转 `/library/`，配色与视觉对齐 `hlsl-functions-guide.html` 的维多利亚 × 莱茵生命仪器风格：顶部 **游标刻度尺**（`00 / 15 / 30 / 45` + hover 滑动铜色指针）+ 左侧 **12 齿不对称黄铜棘轮与象牙棘爪 SVG**（hover 转动 `30°`）+ 底部铜色渐变进度条。
5. **`deploy.js` 远端历史备份与 `--pull`**：见第一节。

### 2026-12-18 重大改版（动态多 Pass + `Properties` + Blender 属性栏）
- **动态多 Pass 引擎**：移除写死的描边面板与固定 3 Tab，统一为 `slot.passes[]` + 顶栏单行 `#editorPassBar` 子菜单（开关 / 重命名 / 排序 / 删除 / 全槽同步 / 5 套纯代码模板）；`buildPassShaders()` 统一解析 `Properties`、`Stencil / ZTest / ZWrite / Blend / Cull / Queue / Tags`、可选 `VertShader` 与 `FragShader`；持久化导出 `slotPasses` 并向后兼容旧存档。
- **Unity 风格 `Properties { ... }` 解析器 + 0ms 实时 Uniform**：`extractProperties()` 用等长空格（保留 `\n`）抹除声明确保报错行号零偏移；全模式（3D 模型 + 2D/3D SDF）支持 `Range / Color / Toggle / Float / Vector` 实时调参、联动全槽开关与表单插入新变量。
- **Blender 风格左侧竖向标签栏（`#mpBlenderRail`）**：`#modelPanel` 切换 `材质槽 / 🎛 参数 / 🖼 贴图槽`，支持 `↗ 独立` / `↙ 停靠` 浮窗切换。
- **Node Wrangler `Alt + 点击` 检视、编辑器优化与模型绑定**：内存注入 `return float4(...)`、修复 Monaco 拖拽选区 `#floatTuner` 冻结与 `float` 冗余补全、修复 3D SDF `resCol.a` 透明输出、桌面顶栏 `文件 ▾` 下拉菜单、按课程/作品隔离模型绑定（`assets/ellen-bust.glb` 用于 `lesson6` / `ch2_2` / `ch2_3`，默认兜底 `BevelCube`）。

---

## 三、已踩过并修复的关键底层坑（后续修改请务必保留！）

1. **`smoothstep(edge0, edge1, x)` 必须严格满足 `edge0 < edge1`**：需要反转渐变时写 `1.0 - smoothstep(0.02, 0.08, d)`，绝不能写 `smoothstep(0.08, 0.02, d)`。
2. **WebGL1 / GLSL ES 1.00 严格限制**：循环上界须为编译期整型常量，循环变量参与浮点运算时显式转 `float(i)`；`normalize(diff)` 前须检查 `dot(diff, diff) > 0.00001`；`pow()` 底数确保非负；禁用 `dFdx/dFdy` 与 `float2x2`。
3. **Three.js Stencil 与透明输出**：`WebGLRenderer` 必须开启 `stencil: true`，使用模板的材质设 `mat.stencilWrite = true`；因开启 `alpha: true`，`Blend Off` 时强制输出 `alpha = 1.0`，开启混合时再输出 `clamp(outCol.a, 0.0, 1.0)`。
4. **`Properties` 类型映射**：`Float / Int / Toggle` 声明为 GLSL `uniform float`；`Color / Vector` 对应 `uniform vec4`（`THREE.Vector4`）。
5. **行号零偏移**：`extractProperties` 与 `extractRenderState` 抹除指令时必须用**等长空格替换且保留所有 `\n`**。
6. **Node Wrangler 注入兼容性**：禁用全局 `.xxx` 标量正则替换；`FragShader` / `Pass2Frag` / `OutlineFrag` 均支持检视；`Properties` 变量未在函数体内重新赋值时从 `bodyStart` 直接注入。
7. **SkinnedMesh 与 PMX 多材质兼容**：Pass 覆盖层须对 `SkinnedMesh` 调用 `.bind(mesh.skeleton, mesh.bindMatrix)`，多材质缺失某 index Pass 时用 `dummyHiddenMat` 占位。
8. **其他不变量**：Vertex Shader 必含 `#include <skinbase_vertex>`、`var modelStudio / orientationGizmo` 防 TDZ；每次改动通过 `node deploy.js` 验证内联 JS 语法与 SHA256 后原子上线。
9. **Windows Git 代理坑**：`git-credential-manager` 不支持 `socks5://`，全局 `http.proxy / https.proxy` 统一配置为 `http://127.0.0.1:7897`。

---

## 四、后续可继续迭代的方向

- [ ] **合并家里周末未交接的小改动（如有）**：回家后先对比本地旧版 `hlsl-playground.html` 与 GitHub `main` 版，确认是否有额外改动需 merge。
- [ ] **继续推进第 2 章课程与实战**：完成 `2.5 视差冰裂纹` 手敲 Step 1.3~6，后续继续 `2.2` / `2.3` / `2.4` 及《少女前线 2》PBR+NPR 混合、MatCap、各向异性头发高光、溶解噪波等。
- [ ] **作品库整库 JSON 导入/导出备份**：方便公司与家里之间一键同步「我的作品」与文件夹结构。
- [ ] **Caddy `Cache-Control: no-cache` 配置 & 可选模型保护**：在 `/etc/caddy/Caddyfile` 中为 `index.html` 加 `no-cache` 头免去 `Ctrl+F5`；如有需要可为 `/assets/ellen-bust.glb` 加基础访问控制。
- [ ] **Pass 2 / 多光源辅助**：3D 模型模式下增加辅助补光灯方向控制或实时阴影。
