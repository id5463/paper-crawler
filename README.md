# SSRN 和 arXiv 论文爬虫

这是一个 Python 脚本，用于从包含论文链接的 PDF 文件中提取链接，并下载对应的论文 PDF 文件。

## 功能

- 从 PDF 文件中提取所有 URL 链接
- 将链接按来源分类（SSRN、arXiv、其他）
- 自动下载 arXiv 论文的 PDF 文件
- 尝试下载 SSRN 论文的 PDF 文件（可能因反爬虫机制而失败）
- 保存链接分类信息和下载的论文

## 环境要求

- Python 3.6+
- 依赖包：
  - PyPDF2
  - requests
  - beautifulsoup4
  - arxiv（可选，用于 arXiv API，但脚本使用直接下载方式）

### 安装依赖

```bash
pip install PyPDF2 requests beautifulsoup4 arxiv
```

或使用当前环境中已安装的包。

## 使用方法

### 基本用法

```bash
python paper_crawler.py <PDF文件路径> [输出目录]
```

例如：

```bash
python paper_crawler.py "c (1).pdf" ./papers
```

### 参数说明

- `<PDF文件路径>`：包含论文链接的 PDF 文件路径（必需）
- `[输出目录]`：下载的论文保存目录，默认为 `./papers`（可选）

### 输出结构

脚本运行后，输出目录将包含以下内容：

```
输出目录/
├── links_info.json          # 链接分类信息
├── arxiv/                   # 下载的 arXiv 论文 PDF
│   ├── 2412.19861.pdf
│   └── ...
└── ssrn/                    # SSRN 论文 PDF（如果下载成功）
```

## 注意事项

1. **SSRN 下载限制**：SSRN 网站可能对爬虫进行限制，返回 403 错误。脚本尝试多种方法获取 PDF 链接，但成功率可能较低。如果需要下载 SSRN 论文，建议手动访问链接下载。

2. **链接提取**：PDF 中的链接提取依赖于文本提取的准确性。如果 PDF 是扫描件或链接以图片形式存在，则无法提取。

3. **礼貌爬取**：脚本在请求之间添加了延迟（SSRN 2 秒，arXiv 1 秒），以避免对服务器造成过大压力。请勿过度调整延迟时间。

4. **SSL 证书**：如果遇到 SSL 证书验证错误，可以修改 `download_pdf` 函数的 `verify_ssl` 参数为 `False`（不推荐）。

## 自定义

如需修改请求头、延迟时间或其他参数，请直接编辑 `paper_crawler.py` 文件中的相关变量：

- `session.headers`：请求头设置
- `time.sleep()` 延迟时间
- 分类规则（`filter_links` 函数）

## 许可证

本项目仅供学习研究使用，请遵守相关网站的使用条款，勿用于商业用途。

## 作者

由 Roo 根据用户需求编写。