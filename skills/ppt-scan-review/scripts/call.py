"""One stdio request to the installed local scanner, for sessions without tool discovery."""
import argparse
import asyncio
import base64
import json
from pathlib import Path
import sys
import tomllib
import pywin32_bootstrap
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('tool')
    parser.add_argument('--args',default='{}')
    parser.add_argument('--image',type=Path)
    args=parser.parse_args()
    config=Path.home()/'.codex'/'config.toml'
    with config.open('rb') as stream:
        entry=tomllib.load(stream)['mcp_servers']['ppt_scanner']
    lab=Path(sys.executable).resolve().parents[1]
    server=lab/'app'/'lab_mcp.py'
    if not entry.get('enabled',True) or Path(entry['command']).resolve()!=Path(sys.executable).resolve() or Path(entry['args'][-1]).resolve()!=server:
        raise SystemExit('Check the enabled ppt_scanner entry and portable interpreter.')
    params=StdioServerParameters(command=sys.executable,args=['-B','-X','utf8',str(server)],
                                 env={k:v for k,v in entry.get('env',{}).items() if k=='PPT_PHOTO_ROOT'})
    async with stdio_client(params) as (r,w),ClientSession(r,w) as client:
        await client.initialize()
        result=await client.call_tool(args.tool,json.loads(args.args))
    if result.isError:
        raise SystemExit(result.content[0].text)
    for item in result.content:
        if item.type=='image':
            if not args.image:raise SystemExit('Provide --image with a new PNG path')
            import io
            from PIL import Image
            im=Image.open(io.BytesIO(base64.b64decode(item.data)))
            with args.image.open('xb') as dest:im.save(dest,format='PNG')
            print(args.image.resolve())
        else:print(item.text)


if __name__=='__main__':
    asyncio.run(main())
