## 工具盒子

绿色便捷版

## 依赖

```
pip install -r requirements.txt
```

## 注解

```
@staticmethod
# noinspection PyTypeChecker
# noinspection DuplicatedCode
# noinspection PyShadowingBuiltins
```

## 打包

### 1. 安装 PyInstaller

```
python -m pip install pyinstaller
```

### 2. 打包 exe

```
python -m PyInstaller --onefile --windowed --name WinToolBox main.py
```

```
pyinstaller -F -w --add-data "resources/tasks.json;resources" --name WinToolBox main.py
```