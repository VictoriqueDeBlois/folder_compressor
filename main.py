#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件夹压缩打包脚本
功能：
1. 压缩目录下的每个文件夹
2. 复制压缩包到指定位置
3. 删除本地压缩包
4. 显示进度条
5. 支持断点续传
"""

import os
import shutil
import zipfile
import json
import argparse
from pathlib import Path
from tqdm import tqdm
import time


class FolderCompressor:
    def __init__(self, source_dir, dest_dir, progress_file="compression_progress.json"):
        """
        初始化压缩器
        
        Args:
            source_dir: 源目录路径
            dest_dir: 目标目录路径
            progress_file: 进度记录文件
        """
        self.source_dir = Path(source_dir).resolve()
        self.dest_dir = Path(dest_dir).resolve()
        self.progress_file = progress_file
        self.completed_folders = set()

        # 确保目标目录存在
        self.dest_dir.mkdir(parents=True, exist_ok=True)

        # 加载进度
        self.load_progress()

    def load_progress(self):
        """加载之前的进度记录"""
        if os.path.exists(self.progress_file):
            try:
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.completed_folders = set(data.get('completed', []))
                print(f"已加载进度记录，已完成 {len(self.completed_folders)} 个文件夹")
            except Exception as e:
                print(f"加载进度记录失败: {e}")
                self.completed_folders = set()

    def save_progress(self):
        """保存当前进度"""
        try:
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'completed': list(self.completed_folders),
                    'last_update': time.strftime('%Y-%m-%d %H:%M:%S')
                }, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存进度记录失败: {e}")

    def get_folders_to_compress(self):
        """获取需要压缩的文件夹列表"""
        folders = []
        if not self.source_dir.exists():
            print(f"源目录不存在: {self.source_dir}")
            return folders

        for item in self.source_dir.iterdir():
            if item.is_dir() and item.name not in self.completed_folders:
                folders.append(item)

        return sorted(folders, key=lambda x: x.name)

    def compress_folder(self, folder_path):
        """
        压缩单个文件夹
        
        Args:
            folder_path: 文件夹路径
            
        Returns:
            str: 压缩包路径，失败返回None
        """
        zip_name = f"{folder_path.name}.zip"
        zip_path = self.source_dir / zip_name

        try:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # 递归添加文件夹中的所有文件
                for root, dirs, files in os.walk(folder_path):
                    for file in files:
                        file_path = Path(root) / file
                        # 计算相对路径，保持文件夹结构
                        arcname = file_path.relative_to(folder_path)
                        zipf.write(file_path, arcname)

            return str(zip_path)
        except Exception as e:
            print(f"压缩文件夹 {folder_path.name} 失败: {e}")
            # 如果压缩失败，删除可能创建的不完整zip文件
            if zip_path.exists():
                zip_path.unlink()
            return None

    def copy_and_cleanup(self, zip_path):
        """
        复制压缩包到目标位置并删除原文件
        
        Args:
            zip_path: 压缩包路径
            
        Returns:
            bool: 成功返回True，失败返回False
        """
        try:
            zip_file = Path(zip_path)
            dest_path = self.dest_dir / zip_file.name

            # 复制文件
            shutil.copy2(zip_path, dest_path)

            # 验证复制是否成功
            if dest_path.exists() and dest_path.stat().st_size == zip_file.stat().st_size:
                # 删除原压缩包
                zip_file.unlink()
                return True
            else:
                print(f"复制验证失败: {zip_file.name}")
                return False

        except Exception as e:
            print(f"复制或删除文件失败 {zip_path}: {e}")
            return False

    def run(self):
        """运行压缩打包流程"""
        folders_to_compress = self.get_folders_to_compress()

        if not folders_to_compress:
            print("没有需要压缩的文件夹")
            return

        print(f"源目录: {self.source_dir}")
        print(f"目标目录: {self.dest_dir}")
        print(f"需要处理的文件夹数量: {len(folders_to_compress)}")
        print(f"已完成的文件夹数量: {len(self.completed_folders)}")
        print("-" * 50)

        # 使用tqdm显示进度条
        with tqdm(total=len(folders_to_compress), desc="压缩进度") as pbar:
            for folder in folders_to_compress:
                pbar.set_description(f"正在处理: {folder.name}")

                # 1. 压缩文件夹
                zip_path = self.compress_folder(folder)
                if not zip_path:
                    pbar.write(f"❌ 压缩失败: {folder.name}")
                    continue

                # 2. 复制并删除压缩包
                if self.copy_and_cleanup(zip_path):
                    self.completed_folders.add(folder.name)
                    self.save_progress()
                    pbar.write(f"✅ 完成: {folder.name}")
                else:
                    pbar.write(f"❌ 复制失败: {folder.name}")

                pbar.update(1)

        print(f"\n任务完成！总共处理了 {len(self.completed_folders)} 个文件夹")

    def show_status(self):
        """显示当前状态"""
        all_folders = [item.name for item in self.source_dir.iterdir() if item.is_dir()]
        remaining_folders = [name for name in all_folders if name not in self.completed_folders]

        print(f"源目录: {self.source_dir}")
        print(f"目标目录: {self.dest_dir}")
        print(f"总文件夹数: {len(all_folders)}")
        print(f"已完成: {len(self.completed_folders)}")
        print(f"剩余: {len(remaining_folders)}")

        if remaining_folders:
            print("\n剩余待处理的文件夹:")
            for name in sorted(remaining_folders)[:10]:  # 只显示前10个
                print(f"  - {name}")
            if len(remaining_folders) > 10:
                print(f"  ... 还有 {len(remaining_folders) - 10} 个")

    def reset_progress(self):
        """重置进度记录"""
        if os.path.exists(self.progress_file):
            os.remove(self.progress_file)
            print("进度记录已重置")
        self.completed_folders = set()


def main():
    parser = argparse.ArgumentParser(description="文件夹压缩打包工具")
    parser.add_argument("source", help="源目录路径")
    parser.add_argument("dest", help="目标目录路径")
    parser.add_argument("--status", action="store_true", help="显示当前状态")
    parser.add_argument("--reset", action="store_true", help="重置进度记录")
    parser.add_argument("--progress-file", default="compression_progress.json",
                        help="进度记录文件路径 (默认: compression_progress.json)")

    args = parser.parse_args()

    compressor = FolderCompressor(args.source, args.dest, args.progress_file)

    if args.reset:
        compressor.reset_progress()
        return

    if args.status:
        compressor.show_status()
        return

    try:
        compressor.run()
    except KeyboardInterrupt:
        print("\n\n用户中断，进度已保存")
        print("可以稍后重新运行脚本继续处理")


if __name__ == "__main__":
    main()