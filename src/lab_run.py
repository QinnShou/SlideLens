from pathlib import Path
from datetime import datetime
import sys
from batch_scan import collect
from reconstruct import ROOT, prepare
from lab_export import export


def new_job():
    job = ROOT/'Jobs'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    job.mkdir(parents=True)
    return job


def main(args):
    paths = collect(args)
    paths = [p for p in paths if ROOT/'Jobs' not in p.parents]
    if not paths:
        print('拖入照片或文件夹，或将照片放在 Inbox。')
        return 1
    job = new_job()
    print(job)
    failures=[]
    for i,path in enumerate(paths,1):
        try:
            print(f'{i}/{len(paths)}',path.name)
            prepare(path,job/f'p{i:04}')
        except Exception as e:
            print(e)
            failures.append(f'{path.name} {e}')
    if failures:
        (job/'errors.txt').write_text('\n'.join(failures),encoding='utf8')
    if len(failures)<len(paths):
        print(export(job))
    return int(bool(failures))


if __name__=='__main__':
    sys.exit(main(sys.argv[1:]))
