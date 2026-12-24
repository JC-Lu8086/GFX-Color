# GFX Color 2

Convert Fujifilm GFX 100-series RAF files into synthetic 3FR files for Hasselblad Phocus or render a 16-bit TIFF locally. Both paths offer X2D II and X1D targets.

原作者：[HippsZ](https://www.rednote.com/user/profile/61bc9e3100000000210283c0) · FUJIRaw Bridge BETA V2  
本项目经原作者许可发布。GFX Color 2 将原作的 RAW 转换思路扩展到 GFX 100 / 100S，另提供独立 TIFF 渲染。项目与富士、哈苏均无官方关联。

[下载源码 ZIP](https://github.com/JC-Lu8086/GFX-Color/archive/refs/heads/main.zip) · [发行版与附件](https://github.com/JC-Lu8086/GFX-Color/releases) · [反馈兼容性问题](https://github.com/JC-Lu8086/GFX-Color/issues)

## 与 HippsZ BETA V2 的区别

| 项目 | HippsZ 原版 | GFX Color 2 扩展 |
| --- | --- | --- |
| 输入机型 | GFX 50R、50S、50S II，按 14 位 RAW 检查 | 新增 GFX 100、100S 的 14 / 16 位处理路径。Windows 版保留原有 50 系列路径。 |
| 3FR 输出 | X1D 和 X1D II 兼容模式 | 100 系列可选 X1D 或 X2D II 100C。X2D II 保留约一亿像素，X1D 按四个 Bayer 相位分别缩小至约 5100 万像素。 |
| 颜色标定 | 已有双机标定、色卡校正、插值和白平衡回读 | 分别用两款哈苏的参考 RAW 标定 100 系列，修正亮度和中性灰，并在 Phocus 4.3.1 中实际导出比对。 |
| 免 Phocus 直出 | 所测版本主要输出 3FR | 新增两款风格的 16 位 Adobe RGB TIFF。两种风格都保留 11648 × 8736，通过矩阵、色调曲线和 25³ LUT 近似 Phocus 成色。 |
| 使用方式 | 所提供的版本为 Windows 图形程序 | 保留 Windows 窗口，新增适用于 Apple Silicon Mac 的批量选片器、命令行。 |

对照范围仅限本次提供的 HippsZ BETA V2。下表中的“第一版”和“第二版”均指 GFX Color 的 GFX 100 转换结果。原版没有 GFX 100 输入路径，因此这些色差数据不能用来评价原版。

本组用 GFX 100 的 16 位未压缩 RAF 完成实测。GFX 100S、实拍 14 位和压缩 RAF 仍待验证。

## 先选用途

| 想得到什么 | 选项 | 后续处理 |
| --- | --- | --- |
| 用 Phocus 调色，保留 Bayer 数据 | 3FR | 在 Phocus 里选择该文件夹，点击“输入”，选择“将3FR转换为FFF”，勾选“使用3FR内嵌配置”，调整用“标准”。打开 FFF 调整和输出。 |
| 不打开 Phocus，直接拿到照片 | 直出 TIFF | 独立计算近似色彩，保存为 16 位 Adobe RGB，保留 11648 × 8736。需要网页分享时用色彩管理软件转换到 sRGB。 |

两种路径都可选 X2D II 100C 或 X1D。建议先试 X2D II 的 3FR。二者的 3FR 默认裁切分别为 11656 × 8742 和 8272 × 6200。前者使用富士传感器边缘的额外可见像素，后者按四个 Bayer 相位缩小。3FR 的快速预览独立生成，最终色彩以 Phocus 解码输出为准。两条路径都针对 SDR。

普通照片使用相机白平衡。测试棚模式按本次 GFX 100 色卡的中性块校正，仅用于复现实验。不要把这组白平衡固定用于其他光源。不同镜头、光线、ISO 和机身可能需要重新调整白平衡与曝光。

## 从源码运行

在项目目录中执行以下命令。命令行版使用当前虚拟环境，macOS 双击启动器则使用系统 Python。请保留 RAF 原件。合成 3FR 的设备信息来自模板，直出 TIFF 是对 Phocus 输出的近似，无法保证与哈苏实拍一致。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python bridge.py --help
python bridge.py --target X2D2 --format raw -o ./output "/path/to/photo.RAF"
```

## Mac 版

从源码 ZIP 运行时，可在解压目录中执行 `zsh GFX_Bridge.command`，首次编译选片器需要 Apple 命令行开发工具。使用 Release 提供的 GFXColor2_Mac_Source.zip 时，保留整个文件夹，解压后双击 GFX_Bridge.command。选片时可多选，选择机型、3FR 或 TIFF 或两者、白平衡，再选输出文件夹。命令行也能单独运行。示例在本目录下执行。

```sh
/usr/bin/python3 bridge.py --target X2D2 --format raw -o ./output "/path/to/photo.RAF"
/usr/bin/python3 bridge.py --target X1D --format tiff --ev -0.3 -o ./output "/path/to/photo.RAF"
/usr/bin/python3 bridge.py --target both --format both --studio -o ./output "/path/to/100S.raf"
```

双击启动使用 /usr/bin/python3。运行需要 Python 3.9+、NumPy 和 Pillow 9.1+。压缩文件尝试 rawpy，Mac 缺少 rawpy 时尝试 Siril 自带的 LibRaw 0.21。程序未自动安装任何组件。选择器针对 Apple Silicon 编译，附 Objective-C 源码，未经 Apple 公证。每张全幅直出约 611 MB，选全部四种输出时预留至少 1.6 GB。EV 选项只影响直出 TIFF。

## Windows 修改版

Windows 预编译版 GFXColor2_Win64.exe 在 Releases 中单独分发。程序未签名，基于 HippsZ BETA V2 副本，保留原版 50 系列路径，100 系列使用新增逻辑。在原窗口的处理模式中选择对应的 3FR 或直出 TIFF。第一项默认将 100 系列交给 X2D II，50 系列交给原版 X1D。两种目标机型均有独立的测试棚选项。命令行用法如下。

```powershell
.\GFXColor2_Win64.exe --x2d2 "D:\Output" "D:\Input\photo.RAF"
.\GFXColor2_Win64.exe --tiff-x1d "D:\Output" "D:\Input\photo.RAF"
```

也可以用 --x1d、--tiff-x2d2。四种新增参数均可追加 -studio。重建只接受与 patch_windows.py 中 EXPECTED 校验值一致的原版 EXE，使用 CPython 3.9 或 3.10 运行 python patch_windows.py 原版路径 新文件路径。程序保留原版运行环境和第三方依赖。未对原程序做完整安全审计。

## 验证与局限

实测输入的文件名为 100S.raf，机内标记为 GFX 100，16 位未压缩。两份目标 3FR 均已在 macOS 的 Phocus 4.3.1 中实际导入、生成 FFF、用 16 位 TIFF 预设输出，内嵌 Adobe RGB (1998)。真实的 X1D、X2D II 参考原片经过同一流程。直出处理用第二版转换片的 Phocus 渲染拟合色调曲线、颜色矩阵和 25³ 残差校正表。没有提取官方 LUT，也没有使用或写入相机固件。

在每个色块中心取 100 × 100 像素的 RGB 中位数，依据 Adobe RGB (1998) 转为 D65 Lab，计算每个色块的 ΔE76，再对 24 块求算术平均。数值越低越接近参考图。没有事后校正亮度。

| 目标参考 | 第一版经 Phocus | 第二版经 Phocus | 第二版直出 | 直出与第二版 Phocus 之间 |
| --- | ---: | ---: | ---: | ---: |
| X2D II | 7.50 | 2.15 | 2.30 | 0.47 |
| X1D | 11.57 | 1.41 | 1.63 | 0.48 |

本组色卡参与拟合。相机拍摄时间、镜头和曝光条件不同，X2D II 场景里的色卡版本也有变化。结果只用于比较这组棚拍，无法证明其他光源、实拍肤色、高光和暗部的表现。强光下保留约 72% 以下的线性响应，更高部分使用柔和压缩。Studio 模式下 X1D 约 0.012% 采样越界截断，X2D II 没有越界。3FR 是经过转换的衍生文件，不能用于证明拍摄设备。私有镜头或机身校准字段可能沿用模板。本次 Phocus 把 X1D 衍生片的镜头识别成 XCD 90，原片实际为 GF120mm。使用时检查镜头校正，避免套用不相符的镜头参数。

尚未用真实 GFX 100S、原生 14 位或压缩 RAF 做本版实拍验证。Mac 命令行和 Windows 包中抽取的新算法均已运行，Windows 应用界面和 Mac 选片器未完整交互测试。

## 复算

发布包不含测试原片、参考 TIFF、相机固件或原版 EXE。

calibration 下保留本组样片的实验脚本，正常转换无需运行。脚本使用这批文件特有的图像尺寸、TIFF 偏移与色卡位置。若更换素材，需重新确定对应值。复算时在独立目录复制 calibrate.py 及 calibration 内脚本，原始四张图放在 IMG 中。将第一轮和第二轮的 Phocus 原始、未压缩的大端 TIFF 按原导出名称放在 HBtest/rendered 中，将第二轮富士转换片 TIFF 另放至 HBtest/v2render。依次运行 rawfit.py、train.py、lut.py。若要使用重新拟合的系数，先在副本中检查生成的 coeff.py、profiles.py，勿覆盖现用版本。
