# Dense Scene 3D Reconstruction：1 天核心学习路线

## 1. 学习目标

本路线面向需要快速理解并讲解本项目的人。目标不是在一天内掌握三维视觉的全部数学推导，而是能够：

- 解释项目从多张 RGB 图像生成稠密点云的完整流程；
- 理解 OpenCV、COLMAP、OpenMVS 和 Open3D 各自负责什么；
- 看懂特征匹配、相机位姿、稀疏点云、稠密点云和主要指标；
- 独立运行现有 Demo，并能说明常见失败原因；
- 知道后续需要深入学习哪些知识。

## 2. 项目技术路线

```mermaid
flowchart LR
    A[重叠 RGB 图像] --> B[图像检查与预处理<br/>OpenCV]
    B --> C[特征提取与匹配<br/>SIFT / ORB]
    C --> D[相机位姿与稀疏重建<br/>COLMAP / SfM]
    D --> E[稠密重建<br/>OpenMVS / MVS]
    E --> F[点云过滤与降采样<br/>Open3D]
    F --> G[交互可视化、指标与实验]
```

当前 macOS/Apple Silicon 环境中，COLMAP 用于特征、匹配、相机位姿和稀疏 SfM；由于 COLMAP PatchMatch Dense 需要当前机器不具备的 CUDA 后端，稠密重建使用 OpenMVS CPU fallback。这是项目的已验证路线，不是从零实现 SfM 或 MVS。

## 3. 一天学习安排

建议总学习时间约 8 小时。每个阶段先理解概念，再结合本项目输出观察实际结果。

| 时间 | 学习主题 | 必须理解的核心内容 | 学习成果 |
|---|---|---|---|
| 09:00–10:00 | 项目全景与成像基础 | 像素、焦距、内参、外参、相机坐标系、世界坐标系 | 能解释“二维照片为什么能恢复三维结构” |
| 10:00–11:15 | 特征检测与匹配 | 关键点、描述子、SIFT、ORB、KNN matching、Lowe ratio、RANSAC、inlier | 能判断一张匹配图是否大致可靠 |
| 11:15–12:30 | 多视图几何与 SfM | 视差、重叠、极线几何、本质矩阵、相机位姿、三角测量、Bundle Adjustment | 能解释稀疏点云和注册图片数量的含义 |
| 13:30–14:30 | 稀疏与稠密重建 | SfM 与 MVS 的区别、深度图、邻视图融合、稠密点云 | 能解释为什么稠密重建必须建立在可靠位姿上 |
| 14:30–15:15 | 点云处理 | PLY、点坐标/颜色、voxel downsampling、离群点过滤、点数与质量的关系 | 能使用 Open3D 查看和基本处理点云 |
| 15:15–16:00 | 工程 Pipeline | 数据验证、配置、外部命令、日志、Run ID、metrics、fallback | 能说清可复现工程与单次命令实验的区别 |
| 16:00–17:00 | 实际运行 Demo | 运行已有结果展示；查看匹配图、稀疏点云、稠密点云和指标 | 能完成一次现场演示 |
| 17:00–18:00 | 复盘与自测 | 用自己的话复述流程；回答下方问题；记录疑问 | 形成 3–5 分钟项目讲解稿 |

## 4. 各模块最低限度需要掌握的知识

### 4.1 相机模型

先理解针孔相机模型即可。内参描述相机如何把相机坐标投影到像素坐标，主要包括焦距和主点；外参描述相机在世界中的旋转和平移。镜头畸变会使理想投影偏离真实图像，可通过标定估计。

不要求第一天完整推导所有矩阵，但应认识以下关系：

```text
三维点 --相机外参--> 相机坐标 --相机内参/投影--> 二维像素
```

关键词：pinhole camera、intrinsics、extrinsics、focal length、distortion、camera calibration。

### 4.2 特征检测与匹配

- Keypoint：图像中容易被重复找到的局部位置，例如角点或纹理明显处。
- Descriptor：描述关键点周围局部外观的数值向量。
- SIFT：较稳健、通常匹配质量高，但计算较慢。
- ORB：速度快，使用二进制描述子，但在复杂变化下通常不如 SIFT 稳健。
- Ratio Test：过滤含糊的最近邻匹配。
- RANSAC：估计几何模型并剔除不符合几何关系的错误匹配。
- Inlier：通过几何验证的可信匹配。

重点不是“匹配线越多越好”，而是需要足够多、分布均匀、几何一致的 inliers。

### 4.3 SfM 与稀疏重建

Structure from Motion（SfM）从多张重叠照片同时估计相机位姿和场景的稀疏三维点。典型过程为：特征匹配、初始化、三角测量、注册更多图像、Bundle Adjustment。

重点指标：

- Input Images：输入图像数；
- Registered Images：成功估计位姿并加入模型的图像数；
- Registration Rate：注册率；
- Sparse Points：通过多视图几何得到的稀疏三维点数。

### 4.4 MVS 与稠密重建

Multi-View Stereo（MVS）在已知相机位姿的基础上，为大量像素估计深度，再融合为稠密点云。SfM 解决“相机在哪里以及大致结构是什么”，MVS 解决“如何恢复更多表面细节”。

本项目使用 OpenMVS 生成 raw dense point cloud，再用 Open3D 进行过滤和降采样，得到 processed dense point cloud。处理后点数减少并不必然表示质量下降，因为重复点和离群点可能被移除。

### 4.5 点云与 Open3D

点云是大量三维点的集合，每个点通常包含 XYZ 坐标，也可能包含 RGB 颜色和法向量。需要掌握：

- `.ply` 是本项目主要点云文件格式；
- 旋转、缩放和平移查看点云；
- voxel downsampling 用固定体素网格降低点密度；
- statistical outlier removal 用邻域统计剔除离群点；
- 点数只能反映规模，不能单独代表重建质量。

### 4.6 工程化与可复现性

本项目为每次完整运行创建独立 Run ID，并保存配置、日志、指标和结果，避免实验覆盖。遇到失败时，应先看 external command 的 return code、stdout/stderr 和阶段日志，再做最小修复。

## 5. 项目技术栈速查

| 技术 | 在本项目中的职责 | 建议学习深度 |
|---|---|---|
| Python 3.12 | Pipeline、配置、文件管理、指标、脚本入口 | 能读写脚本、函数、异常和 `pathlib` |
| NumPy | 矩阵、图像和点云数值数据 | 数组、shape、索引、矩阵基本运算 |
| OpenCV | 图像读取/验证、SIFT/ORB、匹配、RANSAC、相机标定 | 掌握本项目用到的 API 和输出含义 |
| COLMAP | 特征、匹配、相机位姿、SfM、稀疏点云 | 会使用 CLI、理解模型输出与日志 |
| OpenMVS | macOS 上的 CPU 稠密重建 fallback | 理解输入来自 COLMAP，知道主要阶段即可 |
| Open3D | 点云读取、统计、过滤、降采样、PLY 输出、交互显示 | 能加载、检查、处理和显示点云 |
| YAML / JSON / CSV | 配置、指标和实验结果 | 能阅读和修改配置，理解结果字段 |
| pytest | 项目自身工具函数的回归测试 | 会运行测试并看懂失败信息 |
| Git | 版本管理 | status、diff、add、commit；避免破坏性操作 |

## 6. 当天实际操作

在项目根目录执行：

```bash
cd "/Users/honghaozhang/Documents/硕士课程/Internship - 2"
source .venv/bin/activate
python scripts/run_demo.py --dataset gerrard_hall --run latest
```

如果只想检查结果、不打开图形窗口：

```bash
python scripts/run_demo.py --dataset gerrard_hall --run latest --no-gui
```

运行单元测试：

```bash
pytest -q
```

不要为了学习流程而重复执行耗时的稠密重建；已有成功 Run 足以用于第一天观察和讲解。

## 7. 一天结束时的自测问题

如果能用自己的话回答以下问题，就已经形成了本项目所需的初步认识：

1. 为什么相邻照片必须有较高重叠，而且拍摄时不能只站在原地旋转？
2. SIFT/ORB 的 keypoint、descriptor、match 和 inlier 分别是什么？
3. RANSAC 为什么能帮助过滤错误匹配？
4. 相机内参与外参有什么区别？
5. SfM、MVS、稀疏点云和稠密点云是什么关系？
6. Registered Images 少于 Input Images 表示什么？
7. 为什么 processed dense points 可能少于 raw dense points？
8. 为什么本项目在当前 macOS 上使用 COLMAP + OpenMVS，而不是完全使用 COLMAP Dense？
9. 为什么每次运行都要保存独立 Run ID、配置、日志和指标？
10. 真实手机数据最常见的采集失败原因有哪些？

## 8. 可直接发给网页 GPT 的学习提示词

```text
我正在学习一个 Dense Scene 3D Reconstruction 项目。项目技术路线是：
RGB images → OpenCV 图像检查和 SIFT/ORB 特征实验 → COLMAP SfM/稀疏重建 → OpenMVS CPU 稠密重建 → Open3D 点云处理和可视化 → metrics。

请按照以下要求指导我：
1. 我只有一天，希望先建立直观理解，不要求完整数学证明；
2. 按“概念解释 → 小例子 → 与项目的对应关系 → 3 个自测题”讲解；
3. 依次讲：针孔相机与内外参、特征检测与匹配、RANSAC、SfM/三角测量/Bundle Adjustment、MVS、点云处理；
4. 对必要公式解释每个符号的物理意义；
5. 每完成一个主题先检查我的理解，再进入下一个主题；
6. 不扩展到神经辐射场、3D Gaussian Splatting、SLAM 或深度学习，除非我主动询问。
```

## 9. 后续深入顺序

一天之后，如果需要真正独立开发或改进项目，建议依次深入：

1. 线性代数、坐标变换与最小二乘；
2. 多视图几何、极线约束、本质矩阵和三角测量；
3. 非线性优化与 Bundle Adjustment；
4. 相机标定和畸变模型；
5. SfM/MVS 参数与失败诊断；
6. 点云质量评估、配准、法向量和表面重建。
