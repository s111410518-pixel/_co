# nand2tetris Hack 組譯器

這個專案提供 Python 實作的 Hack 組譯器，可將 nand2tetris `.asm` 檔案組譯成 16 位元 `.hack` 檔案。

## 功能

- 支援 A 指令：`@symbol`、`@number`
- 支援 C 指令：`dest=comp;jump`
- 支援預先定義符號：`R0`～`R15`、`SP`、`LCL`、`ARG`、`THIS`、`THAT`、`SCREEN`、`KBD`
- 支援 `(LABEL)` 與自動變數位址配置（從 RAM 16 開始）
- 支援註解與空行
- 支援單一檔案、單一目錄或遞迴目錄組譯
- 會輸出格式化的組譯錯誤訊息

## 執行方式

組譯單一檔案：

```powershell
python assembler\assembler.py 06\add\Add.asm
```

指定輸出檔案：

```powershell
python assembler\assembler.py 06\add\Add.asm -o 06\add\Add.generated.hack
```

遞迴組譯目標目錄中的所有 `.asm`：

```powershell
python assembler\assembler.py 06
```

執行測試：

```powershell
python -m unittest assembler.test_assembler
```

## 驗證方式

組譯完成後，可使用 nand2tetris Hardware/CPU Emulator 載入產生的 `.hack`，並執行對應的 `.tst` 驗證腳本。
