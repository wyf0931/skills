#!/usr/bin/env python3
"""
ArXiv论文搜索工具

使用 ArXiv API 搜索学术论文并返回结构化结果。
"""

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any, Dict, List


def parse_arxiv_xml(xml_content: str) -> List[Dict[str, Any]]:
    """解析 ArXiv API 返回的 Atom XML 格式"""
    namespace = {
        'atom': 'http://www.w3.org/2005/Atom',
        'arxiv': 'http://arxiv.org/schemas/atom'
    }

    papers = []
    root = ET.fromstring(xml_content)

    for entry in root.findall('atom:entry', namespace):
        # 提取基本信息
        paper_id = entry.find('atom:id', namespace).text
        arxiv_id = paper_id.split('/abs/')[-1] if '/abs/' in paper_id else paper_id

        title = entry.find('atom:title', namespace).text.strip() if entry.find('atom:title', namespace) is not None else ''

        summary = entry.find('atom:summary', namespace).text.strip() if entry.find('atom:summary', namespace) is not None else ''

        # 日期
        published = entry.find('atom:published', namespace).text if entry.find('atom:published', namespace) is not None else ''
        updated = entry.find('atom:updated', namespace).text if entry.find('atom:updated', namespace) is not None else ''

        # 作者
        authors = []
        for author in entry.findall('atom:author', namespace):
            name_elem = author.find('atom:name', namespace)
            if name_elem is not None:
                authors.append(name_elem.text.strip() if name_elem.text else '')

        # 链接
        links = {}
        for link in entry.findall('atom:link', namespace):
            href = link.get('href', '')
            link_type = link.get('type', '')
            title = link.get('title', '')

            if 'abs' in href:
                links['url'] = href
            elif title == 'pdf':
                links['pdf_url'] = href
            elif link_type == 'text/html' and 'html' in href:
                links['html_url'] = href

        # 分类
        primary_cat_elem = entry.find('arxiv:primary_category', namespace)
        primary_category = primary_cat_elem.get('term', '') if primary_cat_elem is not None else ''

        categories = []
        for cat in entry.findall('atom:category', namespace):
            term = cat.get('term', '')
            if term:
                categories.append(term)

        # 额外信息
        comment_elem = entry.find('arxiv:comment', namespace)
        comment = comment_elem.text.strip() if comment_elem is not None and comment_elem.text else None

        journal_ref_elem = entry.find('arxiv:journal_ref', namespace)
        journal_ref = journal_ref_elem.text.strip() if journal_ref_elem is not None and journal_ref_elem.text else None

        doi_elem = entry.find('arxiv:doi', namespace)
        doi = doi_elem.text.strip() if doi_elem is not None and doi_elem.text else None

        paper = {
            'arxiv_id': arxiv_id,
            'title': title,
            'summary': summary,
            'authors': authors,
            'published': published,
            'updated': updated,
            'categories': categories,
            'primary_category': primary_category,
            'comment': comment,
            'journal_ref': journal_ref,
            'doi': doi,
        }

        # 添加链接
        if 'url' in links:
            paper['url'] = links['url']
        if 'pdf_url' in links:
            paper['pdf_url'] = links['pdf_url']
        if 'html_url' in links:
            paper['html_url'] = links['html_url']

        papers.append(paper)

    return papers


def search_arxiv(
    query: str,
    max_results: int = 10,
    start: int = 0,
    sort_by: str = 'relevance',
    sort_order: str = 'descending',
    category: str = None,
    id_list: str = None
) -> Dict[str, Any]:
    """
    搜索 ArXiv 论文

    Args:
        query: 搜索查询字符串
        max_results: 最大返回结果数（1-100）
        start: 分页起始位置
        sort_by: 排序字段 (relevance, lastUpdatedDate, submittedDate)
        sort_order: 排序方向 (ascending, descending)
        category: 限定分类（如 cs.AI）
        id_list: ArXiv ID 列表（逗号分隔），与 query 互斥

    Returns:
        包含搜索结果的字典
    """
    import httpx

    base_url = "https://export.arxiv.org/api/query"

    # 构建查询参数
    params = {
        'search_query': query,
        'start': start,
        'max_results': min(max_results, 100),
        'sortBy': sort_by,
        'sortOrder': sort_order,
    }

    # 如果指定了分类，添加到查询中
    if category:
        params['search_query'] = f"({query}) AND cat:{category}"

    # 如果指定了 id_list，则使用 id_list 而不是 search_query
    if id_list:
        params['search_query'] = f"id_list:{id_list}"

    try:
        response = httpx.get(base_url, params=params, timeout=30.0)
        response.raise_for_status()

        papers = parse_arxiv_xml(response.text)

        return {
            'success': True,
            'total': len(papers),
            'papers': papers,
            'query': query,
            'category': category,
            'sort_by': sort_by,
            'sort_order': sort_order
        }

    except httpx.HTTPError as e:
        return {
            'success': False,
            'error': f'HTTP 请求失败: {str(e)}'
        }
    except Exception as e:
        return {
            'success': False,
            'error': f'解析失败: {str(e)}'
        }


def format_paper(paper: Dict[str, Any], index: int) -> str:
    """格式化单篇论文输出"""
    output = [f"\n{'='*80}"]
    output.append(f"[{index + 1}] {paper['title']}")
    output.append(f"{'='*80}")

    if 'authors' in paper and paper['authors']:
        output.append(f"👥 作者: {', '.join(paper['authors'])}")

    if 'arxiv_id' in paper:
        output.append(f"📄 ArXiv ID: {paper['arxiv_id']}")

    if 'primary_category' in paper and paper['primary_category']:
        output.append(f"🏷️  分类: {paper['primary_category']}")

    if 'published' in paper and paper['published']:
        pub_date = datetime.fromisoformat(paper['published'].replace('Z', '+00:00'))
        output.append(f"📅 发布: {pub_date.strftime('%Y-%m-%d')}")

    if 'summary' in paper and paper['summary']:
        output.append(f"\n📝 摘要:")
        output.append(paper['summary'])

    if 'comment' in paper and paper['comment']:
        output.append(f"\n💡 备注: {paper['comment']}")

    if 'journal_ref' in paper and paper['journal_ref']:
        output.append(f"📚 期刊: {paper['journal_ref']}")

    if 'url' in paper and paper['url']:
        output.append(f"\n🔗 链接: {paper['url']}")

    if 'pdf_url' in paper and paper['pdf_url']:
        output.append(f"📦 PDF: {paper['pdf_url']}")

    if 'html_url' in paper and paper['html_url']:
        output.append(f"🌐 HTML: {paper['html_url']}")

    output.append(f"{'='*80}")

    return '\n'.join(output)


def main():
    parser = argparse.ArgumentParser(
        description='搜索 ArXiv 学术论文',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  # 基本搜索
  %(prog)s --query "transformer architecture" --max 5

  # 按分类搜索
  %(prog)s --query "attention" --category cs.CL --max 10

  # 按作者搜索
  %(prog)s --query "au:hinton" --max 10

  # 按标题搜索
  %(prog)s --query "ti:large language models" --max 10

  # 布尔组合
  %(prog)s --query "(ti:transformer OR ti:attention) AND cat:cs.AI" --max 10

  # 按提交日期排序（最新）
  %(prog)s --query "diffusion models" --sort submittedDate --order descending --max 10

  # 按 ArXiv ID 查询
  %(prog)s --id-list "2401.00001,2301.07041"

  # JSON 输出
  %(prog)s --query "quantum computing" --max 3 --json
        '''
    )

    parser.add_argument('--query', '-q', type=str, help='搜索查询字符串')
    parser.add_argument('--id-list', type=str, help='ArXiv ID 列表（逗号分隔），与 query 互斥')
    parser.add_argument('--max', '-m', type=int, default=10, help='最大返回结果数（默认 10，上限 100）')
    parser.add_argument('--start', '-s', type=int, default=0, help='分页起始位置（默认 0）')
    parser.add_argument('--sort', type=str, default='relevance',
                       choices=['relevance', 'lastUpdatedDate', 'submittedDate'],
                       help='排序字段（默认 relevance）')
    parser.add_argument('--order', type=str, default='descending',
                       choices=['ascending', 'descending'],
                       help='排序方向（默认 descending）')
    parser.add_argument('--category', '-c', type=str, help='限定分类（如 cs.AI, cs.CV）')
    parser.add_argument('--json', action='store_true', help='以 JSON 格式输出')

    args = parser.parse_args()

    if not args.query and not args.id_list:
        parser.print_help()
        sys.exit(1)

    if args.query and args.id_list:
        print("❌ 错误: --query 和 --id-list 不能同时使用")
        sys.exit(1)

    # 执行搜索
    result = search_arxiv(
        query=args.query or '',
        max_results=args.max,
        start=args.start,
        sort_by=args.sort,
        sort_order=args.order,
        category=args.category,
        id_list=args.id_list
    )

    if not result['success']:
        print(f"❌ 搜索失败: {result['error']}")
        sys.exit(1)

    if result['total'] == 0:
        print("🔍 未找到匹配的论文")
        sys.exit(0)

    # 输出结果
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"\n🔍 搜索结果: {result['total']} 篇论文")
        if args.query:
            print(f"📝 查询: {args.query}")
        if args.category:
            print(f"🏷️  分类: {args.category}")
        print(f"📊 排序: {args.sort} ({args.order})\n")

        for idx, paper in enumerate(result['papers']):
            print(format_paper(paper, idx))


if __name__ == '__main__':
    main()