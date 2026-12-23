"""Puts the page, its design and its scripts into one file that can be hosted anywhere.

    python3 build.py [address of the site] [address of the setup file] [--unlisted]

With the address of the site, links to it get the preview picture; with that of the setup file, the download button works.
--unlisted asks search engines not to list the page."""
import hashlib, pathlib, re, sys
here = pathlib.Path(__file__).parent
d = here if (here / 'index.html').exists() else here / 'site'
words = [a for a in sys.argv[1:] if a != '--unlisted']
address, download = (words + ['', ''])[:2]
s = (d / 'index.html').read_text('utf-8')
s = re.sub(r'<link rel="stylesheet" href="([a-z]+\.css)">', lambda m: '<style>\n' + (d / m[1]).read_text('utf-8') + '</style>', s)
s = re.sub(r'<script src="([a-z]+\.js)"></script>', lambda m: '<script>\n' + (d / m[1]).read_text('utf-8').replace('</script', '<\\/script') + '</script>', s)
assert not re.search(r'src="(?!data:)', re.sub(r'<script>.*?</script>', '', s, flags=re.S)), 'something is still outside'
if address:
    address = address.rstrip('/') + '/'
    s = s.replace('<meta name="theme-color"', f'<meta property="og:type" content="website">\n<meta property="og:url" content="{address}">\n<meta property="og:image" content="{address}preview.png">\n<meta name="twitter:card" content="summary_large_image">\n<meta name="theme-color"', 1)
if download:
    assert 'const DOWNLOAD = "";' in s
    s = s.replace('const DOWNLOAD = "";', f'const DOWNLOAD = "{download}";')
    name, sha = re.search(r'SETUP = "([^"]+)", SHA256 = "([0-9A-F]{64})"', s).groups()      # visitors compare the file with this value
    for file in (here / name, here.parent / name):
        if file.exists():
            assert hashlib.sha256(file.read_bytes()).hexdigest().upper() == sha, f'SHA256 in page.js is not that of {file}'
            break
    else:
        print(f'{name} is not here, so its SHA-256 on the page was not checked')
if '--unlisted' in sys.argv:
    s = s.replace('<meta name="theme-color"', '<meta name="robots" content="noindex">\n<meta name="theme-color"', 1)
out = here / 'out'
out.mkdir(exist_ok=True)
(out / 'index.html').write_text(s, 'utf-8')
print(len(s.encode()), 'bytes')
