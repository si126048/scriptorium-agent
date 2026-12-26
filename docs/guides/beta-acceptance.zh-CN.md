# Scriptorium 4.2 公测验收

每个目标单独记录发行包的提交号、版本、SHA-256、操作系统版本、CPU、验收环境和结果。可用本地实机或同架构云端桌面。构建任务与浏览器回归提供工程证据，完整桌面验收还需在对应环境启动实际发行包。

| 目标 | 构建环境 | 发行包 |
| --- | --- | --- |
| Windows x64 | windows-latest | 安装器与便携包 |
| Windows ARM64 | windows-11-arm | 安装器与便携包 |
| macOS x64 | macos-15-intel | 应用包与便携包 |
| macOS ARM64 | macos-15 | 应用包与便携包 |
| Linux x64 | ubuntu-24.04 | DEB 与便携包 |
| Linux ARM64 | ubuntu-24.04-arm | DEB 与便携包 |

## 准备离线案例

构建默认使用展示目录中三份公开见证的固定正文，核对正文哈希并从展示稿脚注恢复引文。可另用仓库外的 C01 资料库复核原文件和阅读稿哈希。导览和主张按展示材料重建，原始运行日志和评审签名不随包分发。

    python scripts/prepare-demo.py
    python scripts/build-desktop-bundle.py --target windows-x64 --demo output/theses-demo.json
    node apps/studio/demo-smoke.mjs output/scriptorium-desktop-4.2.0-windows-x64

替换目标名和资料库路径即可用于其他环境。构建前安装 Studio、Host 和 PyInstaller 依赖。发行构建矩阵默认附带离线案例。修改 Host 后执行完整构建，避免复用旧的冻结程序。

## 验收步骤

1. 校验发行包，使用空工作区和空馆藏启动桌面端。记录首次启动、安装和程序退出结果。
2. 无模型密钥打开快速导览，依次定位第三条的三份原文。确认手稿包含“oder Selbstveränderung”，刊本包含“umwälzende Praxis”，英译本包含“or self-changing”。
3. 检查版本署名与来源，查看长稿及证据，进入完整工作区。修改中文稿并保存，重启后核实修改和英文稿。
4. 导出中英文 Markdown 和 DOCX，打开四份文件，核对草稿标识、脚注和正文。记录本地反馈并核对公开反馈入口。
5. 用本地模拟模型核对硬预算、未知费用、单语重跑、候选稿另存和单节重写。检查现有审稿记录及另一语种稿件。
6. 验证升级和卸载后的数据保留。记录失败步骤及复测结果。六个目标均通过后再同步公测。
