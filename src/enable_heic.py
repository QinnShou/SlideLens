"""Install the optional, hash-pinned HEIC wheel into this portable copy only."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
from urllib.request import urlopen
from zipfile import ZipFile
import sys

URL = ('https://files.pythonhosted.org/packages/29/2b/fbe5feca1819436ee8bba7ab5cc3418e391150ac730c00d4dc02fd3e49e6/'
       'pillow_heif-1.9.0-cp312-cp312-win_amd64.whl')
DIGEST = 'a5386db4c006163f8b8b1196de9ff0ee7665745cd2c4e195ae23b5b003513f5d'


def main():
    dest = Path(sys.executable).resolve().parent / 'packages'
    if dest.parent != Path(__file__).resolve().parents[1] / 'runtime' or not dest.is_dir():
        raise RuntimeError('请在便携版文件夹中运行 Enable-HEIC.cmd。')
    marker = dest / 'pillow_heif' / '.slidelens-installed'
    if not marker.exists():
        print('正在从 PyPI 下载 pillow-heif 1.9.0。不会上传照片。')
        with urlopen(URL, timeout=90) as response:
            wheel = response.read()
        if sha256(wheel).hexdigest() != DIGEST:
            raise ValueError('下载校验失败，已停止安装。')
        with ZipFile(BytesIO(wheel)) as archive:
            for entry in archive.infolist():
                entry.filename = entry.filename.removeprefix('pillow_heif-1.9.0.data/platlib/')
                if entry.filename:
                    archive.extract(entry, dest)
    from PIL import Image
    import pillow_heif
    pillow_heif.register_heif_opener()
    if '.heic' not in Image.registered_extensions():
        raise RuntimeError('HEIC 解码器未注册')
    marker.touch()
    print('HEIC 已启用。现在可以离线处理照片了。')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        sys.exit(f'未能启用 HEIC。请检查网络和文件夹写入权限，再试一次。{exc}')
