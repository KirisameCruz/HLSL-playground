# HLSL 从 0 入门学习笔记（Blender 节点转 Shader 路线）

> **配套练习工具**：同目录下的 `hlsl-playground.html`（线上同步版：https://shader.drunk-with-kirisame.xyz ，支持 2D / 3D SDF 球体・倒角立方体・圆环 / 3D 角色模型多材质槽 + 动态多 Pass + Unity 风格 `Properties` 参数面板 + `Alt+点击` Node Wrangler 变量检视）。

---

## 一、当前学习进度（更新至 2026-12-18）

### 第 1 章：基础与光照（已完成）
- [x] **第 1 课**：渲染管线分工、向量类型、`Swizzle`（`.rgb` / `.xy`）、`lerp` 线性插值
- [x] **第 2 课**：UV 空间与数学画图（`length`、`step`、`smoothstep`、`sin(time)`）
- [x] **第 3 课**：反比例霓虹发光（`0.012 / abs(d - r)`）与 `frac` 空间折叠平铺
- [x] **第 4 课**：3D 法线光照（`N / L / V`、`dot` 点乘、Lambert / Half-Lambert、Fresnel 菲涅尔边缘光）
- [x] **第 5 课**：Blinn-Phong 高光反射（`H = normalize(L + V)`、`pow` 收窄高光、为什么用 `+` 叠加光能而不用 `lerp`）
- [x] **演示课（`lesson6`）**：多材质 NPR 二次元卡通（Ramp 采样 + LightMap + 背面描边 Pass + `Properties` 参数）

### 第 2 章：风格化与二次元渲染（进行中）
- [x] **2.1 赛博全息扫描线**：已掌握扫描线与光带逻辑，探索了 3D SDF 透明输出（`float4(col, alpha)`）与 `Properties` 滑块驱动
- [~] **2.2 二次元眼透原理（多 Pass + Stencil）**：已理解底层心智模型（同一网格按新规则再刷一遍 + Color / Depth / Stencil 三张缓冲纸）；**下一步直接上手改代码实验**（修改 `Ref 1`、`ZTest Greater`、`Cull Back`、`Properties` `_EyeAlpha`）
- [ ] **2.3 SDF 面部卡通阴影 (3D)**（练习场已预置艾莲胸像 + `Face` 槽 `SampleFaceSDF` 课程，待正式学习）
- [ ] **2.4 二次元定向边缘光**（练习场已预置 3D 圆环课程，待正式学习）

---

## 二、Blender 材质节点 ↔ HLSL / ShaderLab 核心速查表

| Blender 工作流 | HLSL / ShaderLab 写法 | 作用与口诀 |
| :--- | :--- | :--- |
| `Texture Coordinate (UV)` | `float2 uv` | 模型/屏幕 UV 坐标（`0.0 ~ 1.0`） |
| `Separate / Combine XYZ` | `v.x`, `v.rgb`, `float3(x,y,z)` | 拆分或重组向量（Swizzle） |
| `Mix` (混合材质表面) | `lerp(a, b, mask)` | 两种材质底色互相覆盖时用 `lerp` |
| `Add Shader` (叠加发光) | `diffuse + rim + spec` | 漫反射 / 高光 / 边缘光属于光能相加，直接用 `+`（需先 `* mask` 再 `+`） |
| `ColorRamp (Constant)` | `step(edge, x)` | 硬切黑白开关 |
| `ColorRamp (Ease)` | `smoothstep(min, max, x)` | 平滑抗锯齿过渡（**注意 `min < max`，不能相等以免除以 0**） |
| `Clamp (0~1)` | `saturate(x)` | 把负数截断为 `0`，大于 `1` 截断为 `1` |
| `Vector Math (Distance)` | `length(uv)` | 计算到原点 `(0,0)` 的距离（画圆神器） |
| `Vector Math (Dot Product)` | `dot(A, B)` | 算两个单位向量的夹角重合度（`1`=同向，`0`=垂直，`-1`=反向） |
| `Vector Math (Normalize)` | `normalize(v)` | 方向不变，长度强行缩回 `1.0`（保证 `dot()` 不爆表） |
| `Math (Power)` / `Gamma` | `pow(x, p)` | `p > 1` 捏尖收窄范围（聚光灯效应）；`p < 1` 提亮暗部 |
| `Mapping (Scale + Repeat)` | `frac(uv * N)` | 只保留小数部分，空间无限平铺 |
| `Solidify + Flip Normals` | 新开 Pass + `Cull Front` + `VertShader` | 同一网格背面沿法线外扩再画一遍描边 |
| `View Layer + Compositor + Cryptomatte` | 多 `Pass` + `Stencil` + `ZTest Greater` | 在同一帧缓冲里边画边盖模板印章，当场做遮罩重绘（如眼透） |
| `Group Input` / 材质属性栏 | 顶部 `Properties { ... }` | 自动生成滑块 / 调色盘 / 开关，实时传 Uniform 给 GPU（0ms 不重编译） |
| `Node Wrangler (Ctrl+Shift+Click)` | 练习场 **`Alt + 点击`** 变量名 | 瞬间预览任意中间变量的灰度/RGB/法线结果（`Esc` 退出） |

---

## 三、核心心智模型速记

### 1. 光照叠加 (`+`) vs 材质覆盖 (`lerp`)
* 真实物理里**光能量是叠加的**（漫反射光 + 边缘光 + 高光），所以在最后输出阶段是 `litCol + rimCol * rimMask + specCol * specMask`。
* 如果是在**混合两种不同的表面物质**（比如金属 vs 塑料、皮肤阴影 tint vs 亮面色），才用 `lerp(shadowTint, float3(1.0), toon)` 或 `lerp(A, B, mask)`。

### 2. Multi-Pass 与 GPU 的“三张草稿纸”（重点理解！）
实时渲染里没有 PS/Blender 合成器那种独立画布图层，**Multi-Pass 是把同一个模型（同一份网格），换一套渲染规则和 Shader 在同一张画布上再刷一遍**。画一帧时 GPU 同时维护三张全屏缓冲纸：
1. **Color Buffer（颜色纸）**：最终呈现在屏幕上的像素颜色。
2. **Depth / Z-Buffer（深度本）**：记录当前最靠前像素的距离；默认 `ZTest LEqual` 只放行更近的像素。
3. **Stencil Buffer（模板印章纸）**：每像素存一个 `0~255` 整数（默认 `0`），相当于实时版 Cryptomatte。

**以 `2.2` 艾莲眼透（3 个 Pass 顺序执行）为例**：
1. **`Hair` 主着色（`Queue Geometry+1`）**：正常画头发，并用 `Stencil { Ref 1; Comp Always; Pass Replace; }` 给头发像素盖上 **`1` 号印章**。
2. **`Eyes` Pass 1（`Queue Geometry+2; ZTest LEqual; ZWrite On;`）**：正常画未被刘海挡住的眼睛；被刘海挡住的被深度门卫拦下。
3. **`Eyes` Pass 2（`Queue Geometry+3; Cull Back; ZTest Greater; ZWrite Off; Blend SrcAlpha OneMinusSrcAlpha; Stencil { Ref 1; Comp Equal; Pass Keep; }`）**：
   * `ZTest Greater`：只放行**被挡住**的眼睛像素；
   * `Stencil Equal 1`：只放行**盖了头发印章 `1`** 的地方（不会透过别的东西穿帮）；
   * `Cull Back`：防止眼睛从后脑勺透出；
   * `Blend`：以 `_EyeAlpha` 半透明叠在刘海上。

### 3. Unity `Properties { ... }` 语法速查（练习场 & Unity 通用）
写在 Shader 文件最顶部（或点面板右上角 `＋` 自动插入）：
```hlsl
Properties {
    _OutlineWidth ("描边粗细", Range(0.0, 0.03)) = 0.008
    _OutlineColor ("描边颜色", Color) = (0.10, 0.08, 0.15, 1.0)
    _UseRim       ("开启边缘光", Toggle) = 1
    _Intensity    ("亮度倍率", Float) = 1.0
    _CustomVec    ("四维向量", Vector) = (1.0, 0.0, 0.0, 1.0)
}
```

---

## 四、给家里 AGY 的无缝交接提示词

回到家新开对话时，直接复制下面这段发给 AGY：

> 我正在从 0 学 HLSL（有 Blender 材质节点基础），你可以称呼我 **kirisame** 或 **雾雨**。请先读取工作区里的 `hlsl-study-notes.md`、`hlsl-playground-handoff.md` 和 `hlsl-playground.html` 了解我目前的全部进度与练习场最新架构。
>
> 目前我已经：
> 1. 掌握第 1 章（1~5 课：UV、SDF 画圆/霓虹、3D Lambert/Fresnel/Blinn-Phong、`normalize`、`pow`、光能 `+` 与 `lerp` 的区别）；
> 2. 练习了 `2.1` 全息透明，并且把练习场升级到了 **动态多 Pass 子菜单 + Blender 竖向属性栏 + 可拆出独立可拖动 `Properties` 参数窗 + 艾莲胸像模型（`assets/ellen-bust.glb`）**；
> 3. 刚在原理上搞懂了“Pass 不是独立图层，而是同一网格换规则重绘 + Color/Depth/Stencil 三张缓冲纸”。
>
> 接下来请带我**直接在练习场里动手实验 `2.2` 二次元眼透（Stencil / ZTest / Cull / Pass 2 调参）**，然后继续学 **`2.3` SDF 面部卡通阴影** 和 **`2.4` 二次元定向边缘光**！
> 教学偏好：语气轻松自然像朋友一样，多用 Blender 节点做类比，重要概念可用交互式 HTML 小组件演示；在练习场中坚持“纯代码入口优先、少写死黑盒”。
