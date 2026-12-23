from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = collect_all('customtkinter')
datas += [('games.json', '.'), ('icon.ico', '.'), ('assets', 'assets'), ('itp', 'itp'), ('tga', 'tga')]

a = Analysis(['app.py'], datas=datas, binaries=binaries, hiddenimports=hiddenimports)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='FnafLauncher', console=False, icon=['icon.ico'])
