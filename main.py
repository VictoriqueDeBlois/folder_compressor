#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
目录批量7z压缩打包脚本
功能：
1. 压缩指定目录下的每个文件夹
2. 复制压缩包到目标位置
3. 删除临时压缩包
4. 显示进度条
5. 支持断点续传
"""

import argparse
import logging
import shutil
import subprocess
import sys
from pathlib import Path

from tqdm import tqdm


class FolderCompressor:
    def __init__(self, source_dir, target_dir, temp_dir=None, log_level=logging.INFO):
        """
        初始化压缩器

        Args:
            source_dir: 源目录路径
            target_dir: 目标目录路径
            temp_dir: 临时目录路径（可选，默认使用源目录）
            log_level: 日志级别
        """
        # 设置日志
        self._setup_logging(log_level)

        self.source_dir = Path(source_dir).resolve()
        self.target_dir = Path(target_dir).resolve()
        self.temp_dir = Path(temp_dir).resolve() if temp_dir else self.source_dir

        # 创建目录
        self.target_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

        # 检查7z命令是否可用
        self.check_7z_available()

    def _setup_logging(self, log_level):
        """设置日志系统"""
        log_format = '%(asctime)s - %(levelname)s - %(message)s'
        logging.basicConfig(
            level=log_level,
            format=log_format,
            handlers=[
                logging.FileHandler('compression.log', encoding='utf-8'),
                # logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)

    def check_7z_available(self):
        """检查7z命令是否可用"""
        try:
            subprocess.run(['7z'], capture_output=True, check=False)
            self.logger.info("7z命令可用")
        except FileNotFoundError:
            self.logger.error("未找到7z命令，请确保已安装7-Zip并添加到PATH环境变量")
            sys.exit(1)

    def get_folders_to_process(self):
        """获取需要处理的文件夹列表"""
        folders = []
        for item in self.source_dir.iterdir():
            if item.is_dir():
                folders.append(item)
        return sorted(folders)

    def get_completed_archives(self):
        """获取已完成的压缩包集合"""
        completed = set()
        if self.target_dir.exists():
            for archive in self.target_dir.glob('*.7z'):
                completed.add(archive.stem)
        return completed

    def compress_folder(self, folder_path, output_path):
        """
        使用7z压缩文件夹

        Args:
            folder_path: 要压缩的文件夹路径
            output_path: 输出的7z文件路径

        Returns:
            bool: 压缩是否成功
        """
        try:
            # 7z压缩命令
            cmd = [
                '7z', 'a',
                '-t7z',           # 使用7z格式
                '-mx=5',          # 压缩级别（0-9，5是默认值）
                '-ms=on',         # 开启固实压缩
                str(output_path),
                str(folder_path)
            ]

            self.logger.info(f"开始压缩: {folder_path.name}")

            # 执行压缩命令
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8'
            )

            if result.returncode == 0:
                self.logger.info(f"压缩成功: {folder_path.name}")
                return True
            else:
                self.logger.error(f"压缩失败: {folder_path.name}")
                self.logger.error(f"错误信息: {result.stderr}")
                return False

        except Exception as e:
            self.logger.error(f"压缩过程出现异常: {folder_path.name}, 错误: {str(e)}")
            return False

    def copy_and_cleanup(self, temp_archive, target_archive):
        """
        复制压缩包到目标位置并删除临时文件

        Args:
            temp_archive: 临时压缩包路径
            target_archive: 目标压缩包路径

        Returns:
            bool: 操作是否成功
        """
        try:
            # 复制文件
            shutil.copy2(temp_archive, target_archive)
            self.logger.info(f"复制成功: {target_archive.name}")

            # 删除临时文件
            temp_archive.unlink()
            self.logger.info(f"删除临时文件: {temp_archive.name}")

            return True

        except Exception as e:
            self.logger.error(f"复制或删除操作失败: {str(e)}")
            return False

    def process_folders(self):
        """处理所有文件夹"""
        # 获取所有需要处理的文件夹
        folders = self.get_folders_to_process()

        if not folders:
            self.logger.info("源目录中没有找到文件夹")
            return

        # 获取已完成的压缩包
        completed = self.get_completed_archives()

        # 过滤出未完成的文件夹
        remaining_folders = [f for f in folders if f.name not in completed]

        self.logger.info(f"总文件夹数: {len(folders)}")
        self.logger.info(f"已完成数: {len(completed)}")
        self.logger.info(f"剩余处理数: {len(remaining_folders)}")

        if not remaining_folders:
            self.logger.info("所有文件夹都已处理完成！")
            return

        # 使用进度条处理剩余文件夹
        success_count = 0
        failed_count = 0

        with tqdm(
                total=len(remaining_folders),
                desc="压缩进度"
        ) as pbar:

            for folder in remaining_folders:
                pbar.set_description(f"处理: {folder.name}")

                # 定义文件路径
                temp_archive = self.temp_dir / f"{folder.name}.7z"
                target_archive = self.target_dir / f"{folder.name}.7z"

                try:
                    # 压缩文件夹
                    if self.compress_folder(folder, temp_archive):
                        # 复制并清理
                        if self.copy_and_cleanup(temp_archive, target_archive):
                            success_count += 1
                            pbar.set_postfix({
                                "成功": success_count,
                                "失败": failed_count
                            })
                        else:
                            failed_count += 1
                            # 如果复制失败，清理临时文件
                            if temp_archive.exists():
                                temp_archive.unlink()
                    else:
                        failed_count += 1
                        # 如果压缩失败，清理可能的临时文件
                        if temp_archive.exists():
                            temp_archive.unlink()

                except KeyboardInterrupt:
                    self.logger.info("用户中断操作")
                    # 清理可能的临时文件
                    if temp_archive.exists():
                        temp_archive.unlink()
                    break
                except Exception as e:
                    self.logger.error(f"处理文件夹 {folder.name} 时出现未知错误: {str(e)}")
                    failed_count += 1
                    # 清理可能的临时文件
                    if temp_archive.exists():
                        temp_archive.unlink()

                pbar.update(1)

        # 输出最终统计
        total_completed = len(completed) + success_count
        self.logger.info(f"处理完成！总计完成: {total_completed}/{len(folders)}")
        if failed_count > 0:
            self.logger.warning(f"失败数量: {failed_count}")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="批量压缩文件夹并复制到目标位置",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python compress_folders.py /path/to/source /path/to/target
  python compress_folders.py /path/to/source /path/to/target --temp /path/to/temp
  python compress_folders.py /path/to/source /path/to/target --verbose
        """
    )

    parser.add_argument('source', help='源目录路径')
    parser.add_argument('target', help='目标目录路径')
    parser.add_argument('--temp', help='临时目录路径（可选）')
    parser.add_argument('--verbose', '-v', action='store_true', help='显示详细日志')

    args = parser.parse_args()

    # 设置日志级别
    log_level = logging.DEBUG if args.verbose else logging.INFO

    # 验证路径
    source_path = Path(args.source)
    if not source_path.exists():
        print(f"错误: 源目录不存在: {args.source}")
        sys.exit(1)

    if not source_path.is_dir():
        print(f"错误: 源路径不是目录: {args.source}")
        sys.exit(1)

    # 创建压缩器并执行
    try:
        compressor = FolderCompressor(
            source_dir=args.source,
            target_dir=args.target,
            temp_dir=args.temp,
            log_level=log_level
        )

        compressor.process_folders()

    except KeyboardInterrupt:
        print("\n用户中断操作")
        sys.exit(0)
    except Exception as e:
        print(f"程序执行出错: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()