#!/usr/bin/env python3
"""
Утилита резервного копирования - Простой и мощный инструмент для бэкапов
Copyright (c) 2025 CHUKEPC
Лицензия: MIT License
"""

__version__ = '1.0.0'
__author__ = 'CHUKEPC'

import os
import sys
import shutil
import json
import hashlib
import argparse
from datetime import datetime
from pathlib import Path
import zipfile
import logging

class BackupUtility:
    """
    Утилита для создания, управления и восстановления резервных копий файлов.

    Возможности:
    - Инкрементальное копирование (только измененные файлы)
    - Поддержка сжатия (ZIP архивы)
    - Ротация резервных копий (автоматическая очистка старых бэкапов)
    - Проверка целостности файлов с помощью MD5 хешей
    - Подробное логирование
    """

    def __init__(self, backup_dir='backups'):
        """
        Инициализация утилиты резервного копирования.

        Args:
            backup_dir (str): Директория для хранения резервных копий
        """
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(exist_ok=True)
        self.metadata_file = self.backup_dir / 'metadata.json'
        self.metadata = self._load_metadata()
        self._setup_logging()

    def _setup_logging(self):
        """Настройка логирования в файл и консоль."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(self.backup_dir / 'backup.log', encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)

    def _load_metadata(self):
        """
        Загрузка метаданных из предыдущих резервных копий.

        Returns:
            dict: Метаданные, содержащие историю бэкапов и хеши файлов
        """
        if self.metadata_file.exists():
            try:
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except json.JSONDecodeError:
                self.logger.warning("Поврежденный файл метаданных, создается новый")
                return {'backups': [], 'file_hashes': {}}
        return {'backups': [], 'file_hashes': {}}

    def _save_metadata(self):
        """Сохранение метаданных в файл."""
        with open(self.metadata_file, 'w', encoding='utf-8') as f:
            json.dump(self.metadata, f, indent=2, ensure_ascii=False)

    def _calculate_hash(self, filepath):
        """
        Вычисление MD5 хеша файла.

        Args:
            filepath (Path): Путь к файлу

        Returns:
            str: MD5 хеш или None при ошибке
        """
        hash_md5 = hashlib.md5()
        try:
            with open(filepath, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
        except Exception as e:
            self.logger.error(f"Ошибка вычисления хеша для {filepath}: {e}")
            return None

    def _file_changed(self, filepath):
        """
        Проверка изменился ли файл с последнего бэкапа.

        Args:
            filepath (Path): Путь к файлу

        Returns:
            bool: True если файл изменился или новый
        """
        str_path = str(filepath)
        current_hash = self._calculate_hash(filepath)

        if current_hash is None:
            return False

        if str_path not in self.metadata['file_hashes']:
            return True

        return self.metadata['file_hashes'][str_path] != current_hash

    def create_backup(self, source_paths, backup_name=None, incremental=True, compress=True):
        """
        Создание резервной копии указанных файлов и директорий.

        Args:
            source_paths (list): Список путей для резервного копирования
            backup_name (str): Имя резервной копии (по умолчанию: timestamp)
            incremental (bool): Копировать только измененные файлы
            compress (bool): Сжимать резервную копию в ZIP архив

        Returns:
            dict: Информация о резервной копии
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_name = backup_name or f'backup_{timestamp}'
        backup_path = self.backup_dir / backup_name

        self.logger.info(f"Создание резервной копии: {backup_name}")

        files_backed_up = []
        total_size = 0

        if compress:
            zip_path = backup_path.with_suffix('.zip')
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for source in source_paths:
                    source = Path(source)
                    if not source.exists():
                        self.logger.warning(f"Путь не существует: {source}")
                        continue

                    if source.is_file():
                        if not incremental or self._file_changed(source):
                            zipf.write(source, source.name)
                            files_backed_up.append(str(source))
                            total_size += source.stat().st_size
                            self.metadata['file_hashes'][str(source)] = self._calculate_hash(source)

                    elif source.is_dir():
                        for root, dirs, files in os.walk(source):
                            for file in files:
                                filepath = Path(root) / file
                                if not incremental or self._file_changed(filepath):
                                    arcname = filepath.relative_to(source.parent)
                                    zipf.write(filepath, arcname)
                                    files_backed_up.append(str(filepath))
                                    total_size += filepath.stat().st_size
                                    self.metadata['file_hashes'][str(filepath)] = self._calculate_hash(filepath)

            backup_info = {
                'name': backup_name,
                'timestamp': timestamp,
                'type': 'инкрементальный' if incremental else 'полный',
                'compressed': True,
                'archive_path': str(zip_path),
                'files_count': len(files_backed_up),
                'total_size': total_size
            }
        else:
            backup_path.mkdir(exist_ok=True)
            for source in source_paths:
                source = Path(source)
                if not source.exists():
                    self.logger.warning(f"Путь не существует: {source}")
                    continue

                if source.is_file():
                    if not incremental or self._file_changed(source):
                        dest = backup_path / source.name
                        shutil.copy2(source, dest)
                        files_backed_up.append(str(source))
                        total_size += source.stat().st_size
                        self.metadata['file_hashes'][str(source)] = self._calculate_hash(source)

                elif source.is_dir():
                    for root, dirs, files in os.walk(source):
                        for file in files:
                            filepath = Path(root) / file
                            if not incremental or self._file_changed(filepath):
                                rel_path = filepath.relative_to(source.parent)
                                dest = backup_path / rel_path
                                dest.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(filepath, dest)
                                files_backed_up.append(str(filepath))
                                total_size += filepath.stat().st_size
                                self.metadata['file_hashes'][str(filepath)] = self._calculate_hash(filepath)

            backup_info = {
                'name': backup_name,
                'timestamp': timestamp,
                'type': 'инкрементальный' if incremental else 'полный',
                'compressed': False,
                'backup_path': str(backup_path),
                'files_count': len(files_backed_up),
                'total_size': total_size
            }

        self.metadata['backups'].append(backup_info)
        self._save_metadata()

        self.logger.info(f"Резервная копия создана: {len(files_backed_up)} файлов, {total_size / (1024*1024):.2f} МБ")
        return backup_info

    def restore_backup(self, backup_name, restore_path='.'):
        """
        Восстановление файлов из резервной копии.

        Args:
            backup_name (str): Имя резервной копии для восстановления
            restore_path (str): Путь для восстановления файлов

        Returns:
            bool: True если успешно, False в противном случае
        """
        backup_info = next((b for b in self.metadata['backups'] if b['name'] == backup_name), None)

        if not backup_info:
            self.logger.error(f"Резервная копия не найдена: {backup_name}")
            return False

        self.logger.info(f"Восстановление из резервной копии: {backup_name}")
        restore_path = Path(restore_path)
        restore_path.mkdir(parents=True, exist_ok=True)

        try:
            if backup_info['compressed']:
                zip_path = Path(backup_info['archive_path'])
                with zipfile.ZipFile(zip_path, 'r') as zipf:
                    zipf.extractall(restore_path)
            else:
                backup_path = Path(backup_info['backup_path'])
                for item in backup_path.rglob('*'):
                    if item.is_file():
                        rel_path = item.relative_to(backup_path)
                        dest = restore_path / rel_path
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(item, dest)

            self.logger.info(f"Восстановление завершено в: {restore_path}")
            return True
        except Exception as e:
            self.logger.error(f"Ошибка при восстановлении: {e}")
            return False

    def list_backups(self):
        """Отображение списка всех доступных резервных копий."""
        if not self.metadata['backups']:
            print("Резервные копии не найдены")
            return

        print(f"\n{'Имя':<25} {'Дата':<20} {'Тип':<15} {'Файлов':<10} {'Размер (МБ)':<15}")
        print("-" * 90)
        for backup in self.metadata['backups']:
            size_mb = backup['total_size'] / (1024 * 1024)
            print(f"{backup['name']:<25} {backup['timestamp']:<20} {backup['type']:<15} {backup['files_count']:<10} {size_mb:<15.2f}")

    def rotate_backups(self, keep_count=5):
        """
        Ротация резервных копий путем удаления старых.

        Args:
            keep_count (int): Количество последних резервных копий для сохранения
        """
        if len(self.metadata['backups']) <= keep_count:
            self.logger.info("Ротация не требуется")
            return

        backups_to_remove = self.metadata['backups'][:-keep_count]

        for backup in backups_to_remove:
            try:
                if backup['compressed']:
                    path = Path(backup['archive_path'])
                else:
                    path = Path(backup['backup_path'])

                if path.exists():
                    if path.is_file():
                        path.unlink()
                    else:
                        shutil.rmtree(path)
                    self.logger.info(f"Удалена старая резервная копия: {backup['name']}")
            except Exception as e:
                self.logger.error(f"Ошибка удаления резервной копии {backup['name']}: {e}")

        self.metadata['backups'] = self.metadata['backups'][-keep_count:]
        self._save_metadata()

def main():
    """Главная точка входа для интерфейса командной строки."""
    parser = argparse.ArgumentParser(
        description='Утилита резервного копирования - Простой и мощный инструмент для бэкапов',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  %(prog)s backup -s /path/to/folder /path/to/file.txt
  %(prog)s restore -n backup_20241223_120000 -r /restore/path
  %(prog)s list
  %(prog)s rotate --keep 3
        """
    )

    parser.add_argument('action', choices=['backup', 'restore', 'list', 'rotate'],
                       help='Действие для выполнения')
    parser.add_argument('-s', '--source', nargs='+',
                       help='Пути для резервного копирования (для действия backup)')
    parser.add_argument('-d', '--destination', default='backups',
                       help='Директория для резервных копий (по умолчанию: backups)')
    parser.add_argument('-n', '--name',
                       help='Имя резервной копии (для действий backup/restore)')
    parser.add_argument('-r', '--restore-path', default='.',
                       help='Путь для восстановления (по умолчанию: текущая директория)')
    parser.add_argument('--no-incremental', action='store_true',
                       help='Отключить инкрементальное копирование (полный бэкап)')
    parser.add_argument('--no-compress', action='store_true',
                       help='Отключить сжатие')
    parser.add_argument('--keep', type=int, default=5,
                       help='Количество резервных копий для сохранения при ротации (по умолчанию: 5)')
    parser.add_argument('--version', action='version',
                       version=f'%(prog)s {__version__}')

    args = parser.parse_args()

    util = BackupUtility(args.destination)

    if args.action == 'backup':
        if not args.source:
            parser.error("действие backup требует указания --source/-s")
        util.create_backup(args.source, args.name,
                          incremental=not args.no_incremental,
                          compress=not args.no_compress)

    elif args.action == 'restore':
        if not args.name:
            parser.error("действие restore требует указания --name/-n")
        success = util.restore_backup(args.name, args.restore_path)
        sys.exit(0 if success else 1)

    elif args.action == 'list':
        util.list_backups()

    elif args.action == 'rotate':
        util.rotate_backups(args.keep)

if __name__ == '__main__':
    main()