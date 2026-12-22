#!/usr/bin/env python3
"""
从 ArXiv HTML 版本提取 Markdown 格式内容

使用 trafilatura 从 ArXiv HTML 页面提取结构化的 Markdown 内容。
需要安装 trafilatura: uv tool install trafilatura 或 pip install trafilatura
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Optional


def extract_markdown_with_trafilatura(
    arxiv_id: str,
    output_file: Optional[Path] = None,
    include_links: bool = True,
    include_images: bool = True,
    include_formatting: bool = True,
    precision_mode: bool = True
) -> str:
    """
    使用 trafilatura 从 ArXiv HTML 提取 Markdown

    Args:
        arxiv_id: ArXiv ID（如 2401.00001v1）
        output_file: 输出文件路径（可选）
        include_links: 是否保留链接
        include_images: 是否保留图片
        include_formatting: 是否保留格式（粗体、斜体等）
        precision_mode: 精确模式（推荐）

    Returns:
        Markdown 格式的论文内容
    """
    # 构建 ArXiv HTML URL
    html_url = f"https://arxiv.org/html/{arxiv_id}"

    # 构建 trafilatura 命令
    cmd = ["trafilatura", "-u", html_url, "--markdown"]

    if include_links:
        cmd.append("--links")
    if include_images:
        cmd.append("--images")
    if include_formatting:
        cmd.append("--formatting")
    if precision_mode:
        cmd.append("--precision")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode != 0:
            print(f"❌ trafilatura 执行失败:")
            print(f"stderr: {result.stderr}")
            sys.exit(1)

        markdown_content = result.stdout

        if not markdown_content.strip():
            print(f"❌ 未能从 {html_url} 提取内容")
            print("💡 提示: 较旧的论文可能没有 HTML 版本")
            sys.exit(1)

        # 保存到文件
        if output_file:
            output_file.parent.mkdir(parents=True, exist_ok=True)
            output_file.write_text(markdown_content, encoding='utf-8')
            print(f"✅ 已保存到: {output_file}")

        return markdown_content

    except subprocess.CalledProcessError as e:
        print(f"❌ trafilatura 执行失败: {e}")
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print("❌ 提取超时（60秒）")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 发生错误: {e}")
        sys.exit(1)


def check_trafilatura_installed() -> bool:
    """检查 trafilatura 是否已安装"""
    try:
        result = subprocess.run(
            ["trafilatura", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(
        description='从 ArXiv HTML 版本提取 Markdown 格式内容',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  # 提取论文为 Markdown（打印到标准输出）
  %(prog)s --arxiv-id 2401.00001v1

  # 提取并保存到文件
  %(prog)s --arxiv-id 2401.00001v1 --output paper.md

  # 提取并保存到指定目录
  %(prog)s --arxiv-id 2401.00001v1 --output papers/transformer.md

  # 不包含图片
  %(prog)s --arxiv-id 2401.00001v1 --no-images

  # 不包含格式（纯文本）
  %(prog)s --arxiv-id 2401.00001v1 --no-formatting --no-links

安装 trafilatura:
  uv tool install trafilatura
  或
  pip install trafilatura
        '''
    )

    parser.add_argument('--arxiv-id', '-a', type=str, required=True,
                       help='ArXiv ID（如 2401.00001v1）')
    parser.add_argument('--output', '-o', type=str, help='输出文件路径（可选）')
    parser.add_argument('--no-links', action='store_true', help='不包含链接')
    parser.add_argument('--no-images', action='store_true', help='不包含图片')
    parser.add_argument('--no-formatting', action='store_true', help='不包含格式（粗体、斜体等）')
    parser.add_argument('--no-precision', action='store_true', help='不使用精确模式')

    args = parser.parse_args()

    # 检查 trafilatura 是否已安装
    if not check_trafilatura_installed():
        print("❌ 错误: 未找到 trafilatura")
        print("\n请安装 trafilatura:")
        print("  uv tool install trafilatura")
        print("  或")
        print("  pip install trafilatura")
        sys.exit(1)

    # 解析输出路径
    output_path = None
    if args.output:
        output_path = Path(args.output).expanduser()

    # 提取 Markdown
    markdown_content = extract_markdown_with_trafilatura(
        arxiv_id=args.arxiv_id,
        output_file=output_path,
        include_links=not args.no_links,
        include_images=not args.no_images,
        include_formatting=not args.no_formatting,
        precision_mode=not args.no_precision
    )

    # 如果没有指定输出文件，打印到标准输出
    if not args.output:
        print(markdown_content)


if __name__ == '__main__':
    main()