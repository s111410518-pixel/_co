# nand2tetris Jack 編譯器

此資料夾包含 Python 實作的 Jack 編譯器，可將 Jack `.jack` 原始碼編譯成 VM `.vm` 檔案。

## 實作範圍

- Lexical analysis：關鍵字、識別符、整數、字串、符號與註解
- Symbol table：static、field、arg、var 管理
- Syntax analysis：class、subroutine、parameter、variable、statement 與 expression
- VM code generation：
  - 算術與邏輯運算
  - 變數、陣列、欄位與靜態變數
  - constructor、function、method 呼叫
  - `if`、`while` 與 `return`
  - 字串常數與標準函式呼叫

## 使用方式

編譯單一檔案：

```powershell
python jack_compiler\jack_compiler.py 11\Seven\Main.jack
```

編譯整個資料夾：

```powershell
python jack_compiler\jack_compiler.py 11\Seven
python jack_compiler\jack_compiler.py 11\Average
python jack_compiler\jack_compiler.py 10\Square
```

執行測試：

```powershell
python -m unittest jack_compiler.test_jack_compiler
```
