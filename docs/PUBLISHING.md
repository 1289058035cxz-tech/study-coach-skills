# 发布 v0.3.0

1. 从最新 main 新建分支，按原路径合并改动。不要上传安装目录、个人状态、笔记、压缩包或额外外层目录。若有其他改动先对比合并。
2. 在仓库根目录运行 `python3 -B scripts/check_release.py` 和 `python3 -B -m unittest discover -s tests -v`。检查差异；两个入口与 VERSION 均应为 0.3.0。
3. 提交 `Release v0.3.0: adaptive study and spaced review`，发起合并请求，检查 Actions 通过后合并。
4. 在 Releases 新建版本，选择合并后的提交并创建新标签 `v0.3.0`。若已存在则停止核对，不移动旧标签。标题：`v0.3.0 · 自适应带学与间隔复习`，复制[版本说明](RELEASE-v0.3.0.md)，预览无误后发布。

历史：[v0.2.1](RELEASE-v0.2.1.md) · [v0.2.0](RELEASE-v0.2.0.md)。
