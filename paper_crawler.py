#!/usr/bin/env python3
"""
爬取SSRN和arXiv论文的爬虫程序。
从给定的PDF文件中提取链接，筛选出SSRN和arXiv的链接，然后下载对应的论文PDF。
"""

import re
import sys
import os
import requests
from urllib.parse import urlparse, urljoin
from typing import List, Optional
import PyPDF2
import time
import json
import bs4  # beautifulsoup4

# 全局会话，用于保持连接和请求头
session = requests.Session()
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Accept-Encoding': 'gzip, deflate',
    'DNT': '1',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
})

def extract_links_from_pdf(pdf_path: str) -> List[str]:
    """
    从PDF文件中提取所有URL链接（包括文本链接和注解链接）。
    
    参数:
        pdf_path: PDF文件路径
        
    返回:
        链接列表
    """
    links = []
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            for page_num, page in enumerate(reader.pages):
                # 提取文本中的链接
                text = page.extract_text()
                urls = re.findall(r'https?://[^\s\)\]]+', text)
                links.extend(urls)
                
                # 提取注解中的链接
                if '/Annots' in page:
                    annots = page['/Annots']
                    if annots:
                        for annot in annots:
                            annot_obj = annot.get_object()
                            if '/A' in annot_obj:
                                a = annot_obj['/A']
                                if '/URI' in a:
                                    uri = a['/URI']
                                    if isinstance(uri, str):
                                        links.append(uri)
    except Exception as e:
        print(f"读取PDF文件时出错: {e}")
    return links

def filter_links(links: List[str]) -> dict:
    """
    将链接按来源分类（SSRN、arXiv、其他）。
    
    参数:
        links: 链接列表
        
    返回:
        字典，包含'ssrn'、'arxiv'、'other'三个键
    """
    ssrn_links = []
    arxiv_links = []
    other_links = []
    
    for link in links:
        parsed = urlparse(link)
        netloc = parsed.netloc.lower()
        if 'ssrn.com' in netloc or 'papers.ssrn.com' in netloc:
            ssrn_links.append(link)
        elif 'arxiv.org' in netloc:
            # 将所有arXiv域名链接视为arXiv链接（排除根域名）
            # 如果路径为空或仅为'/'，则很可能是主页，跳过
            if parsed.path.strip('/') == '':
                other_links.append(link)
            else:
                arxiv_links.append(link)
        else:
            other_links.append(link)
    
    return {
        'ssrn': ssrn_links,
        'arxiv': arxiv_links,
        'other': other_links
    }

def download_pdf(url: str, output_dir: str, verify_ssl: bool = True) -> Optional[str]:
    """
    下载PDF文件并保存到指定目录。
    
    参数:
        url: PDF的URL
        output_dir: 输出目录
        verify_ssl: 是否验证SSL证书
        
    返回:
        保存的文件路径，如果失败则返回None
    """
    try:
        response = session.get(url, timeout=15, verify=verify_ssl)
        response.raise_for_status()
        # 检查内容类型是否为PDF
        content_type = response.headers.get('Content-Type', '').lower()
        if 'pdf' not in content_type and not url.lower().endswith('.pdf'):
            print(f"警告: URL {url} 返回的内容类型不是PDF: {content_type}")
        # 从URL中提取文件名
        filename = os.path.basename(urlparse(url).path)
        if not filename:
            filename = 'downloaded.pdf'
        if not filename.endswith('.pdf'):
            filename += '.pdf'
        # 确保文件名合法
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        # 确保文件名唯一
        counter = 1
        base_name, ext = os.path.splitext(filename)
        while os.path.exists(os.path.join(output_dir, filename)):
            filename = f"{base_name}_{counter}{ext}"
            counter += 1
        filepath = os.path.join(output_dir, filename)
        with open(filepath, 'wb') as f:
            f.write(response.content)
        print(f"已下载: {filepath}")
        return filepath
    except Exception as e:
        print(f"下载 {url} 时出错: {e}")
        return None

def fetch_arxiv_paper(arxiv_url: str, output_dir: str) -> Optional[str]:
    """
    从arXiv下载论文PDF。
    直接使用PDF URL格式：https://arxiv.org/pdf/{arxiv_id}.pdf
    """
    try:
        # 从URL中提取arXiv ID
        match = re.search(r'arxiv\.org/(?:abs|pdf)/([0-9]+\.[0-9]+)(?:\.pdf)?', arxiv_url)
        if not match:
            print(f"无法从URL中提取有效的arXiv ID: {arxiv_url}")
            return None
        arxiv_id = match.group(1)
        # 构建PDF URL
        pdf_url = f'https://arxiv.org/pdf/{arxiv_id}.pdf'
        # 下载
        return download_pdf(pdf_url, output_dir, verify_ssl=True)
    except Exception as e:
        print(f"获取arXiv论文 {arxiv_url} 时出错: {e}")
        return None

def fetch_ssrn_paper(ssrn_url: str, output_dir: str) -> Optional[str]:
    """
    从SSRN下载论文PDF。
    尝试多种方法获取PDF链接。
    """
    # 方法1：直接访问抽象页面并查找PDF链接
    try:
        # 确保URL是完整格式
        if 'abstract_id' not in ssrn_url and 'abstract=' not in ssrn_url:
            # 假设URL格式为 https://ssrn.com/abstract=1234567
            # 转换为 papers.ssrn.com 的抽象页面
            if 'ssrn.com/abstract=' in ssrn_url:
                ssrn_url = ssrn_url.replace('ssrn.com', 'papers.ssrn.com')
        response = session.get(ssrn_url, timeout=15, verify=True)
        response.raise_for_status()
        soup = bs4.BeautifulSoup(response.text, 'html.parser')
        # 查找PDF下载链接
        pdf_link = None
        # 尝试查找包含 'Download' 文本的链接
        for a in soup.find_all('a', href=True):
            href = a['href']
            text = a.get_text(strip=True).lower()
            if 'download' in text and href.endswith('.pdf'):
                pdf_link = href
                break
        if not pdf_link:
            # 查找所有PDF链接
            for a in soup.find_all('a', href=True):
                href = a['href']
                if href.endswith('.pdf'):
                    pdf_link = href
                    break
        if not pdf_link:
            # 查找 meta 标签中的 PDF URL
            meta = soup.find('meta', {'name': 'citation_pdf_url'})
            if meta and meta.get('content'):
                pdf_link = meta['content']
        if pdf_link:
            # 转换为绝对URL
            if not pdf_link.startswith('http'):
                pdf_link = urljoin(ssrn_url, pdf_link)
            print(f"找到PDF链接: {pdf_link}")
            return download_pdf(pdf_link, output_dir, verify_ssl=True)
    except Exception as e:
        print(f"解析SSRN页面时出错: {e}")
    
    # 方法2：尝试标准的PDF下载URL模式
    # 从URL中提取抽象ID
    abstract_id = None
    match = re.search(r'abstract[=_]?id[=_]?(\d+)', ssrn_url, re.IGNORECASE)
    if not match:
        match = re.search(r'/(\d+)$', ssrn_url)
    if match:
        abstract_id = match.group(1)
    if abstract_id:
        # 尝试常见的PDF下载URL
        pdf_urls = [
            f'https://papers.ssrn.com/sol3/papers.cfm?abstract_id={abstract_id}',
            f'https://papers.ssrn.com/sol3/Delivery.cfm?abstractid={abstract_id}',
            f'https://papers.ssrn.com/sol3/papers.cfm?abstract_id={abstract_id}&mirid=1',
        ]
        for pdf_url in pdf_urls:
            print(f"尝试PDF URL: {pdf_url}")
            result = download_pdf(pdf_url, output_dir, verify_ssl=True)
            if result:
                return result
    # 方法3：直接在URL后添加.pdf（最后的手段）
    pdf_url = ssrn_url + '.pdf'
    print(f"尝试回退URL: {pdf_url}")
    return download_pdf(pdf_url, output_dir, verify_ssl=True)

def main(pdf_path: str, output_dir: str = './papers'):
    """
    主函数：从PDF提取链接，下载论文。
    """
    if not os.path.exists(pdf_path):
        print(f"PDF文件不存在: {pdf_path}")
        return
    
    os.makedirs(output_dir, exist_ok=True)
    
    print("正在从PDF提取链接...")
    links = extract_links_from_pdf(pdf_path)
    print(f"找到 {len(links)} 个链接")
    
    categorized = filter_links(links)
    print(f"SSRN 链接: {len(categorized['ssrn'])}")
    print(f"arXiv 链接: {len(categorized['arxiv'])}")
    print(f"其他链接: {len(categorized['other'])}")
    
    # 下载SSRN论文
    ssrn_dir = os.path.join(output_dir, 'ssrn')
    os.makedirs(ssrn_dir, exist_ok=True)
    for i, url in enumerate(categorized['ssrn']):
        print(f"处理SSRN链接 ({i+1}/{len(categorized['ssrn'])}): {url}")
        fetch_ssrn_paper(url, ssrn_dir)
        time.sleep(2)  # 礼貌性延迟
    
    # 下载arXiv论文
    arxiv_dir = os.path.join(output_dir, 'arxiv')
    os.makedirs(arxiv_dir, exist_ok=True)
    for i, url in enumerate(categorized['arxiv']):
        print(f"处理arXiv链接 ({i+1}/{len(categorized['arxiv'])}): {url}")
        fetch_arxiv_paper(url, arxiv_dir)
        time.sleep(1)
    
    # 可选：保存链接信息
    info_path = os.path.join(output_dir, 'links_info.json')
    with open(info_path, 'w', encoding='utf-8') as f:
        json.dump(categorized, f, indent=2)
    print(f"链接信息已保存至 {info_path}")
    print("完成！")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("用法: python paper_crawler.py <pdf文件路径> [输出目录]")
        sys.exit(1)
    pdf_file = sys.argv[1]
    output = sys.argv[2] if len(sys.argv) > 2 else './papers'
    main(pdf_file, output)
