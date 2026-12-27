# nand2tetris VM 轉譯器

此資料夾包含 Python 實作的 Hack VM 轉譯器，可將 nand2tetris `.vm` 檔案轉換為 `.asm`。

## 支援功能

- 堆疊算術：`add`、`sub`、`neg`、`and`、`or`、`not`
- 比較：`eq`、`lt`、`gt`
- 記憶體段：`local`、`argument`、`this`、`that`、`constant`、`static`、`temp`、`pointer`
- 流程控制：`label`、`goto`、`if-goto`
- 函式：`function`、`call`、`return`
- 單一 `.vm` 檔案轉譯
- 目錄遞迴轉譯並產生 `Sys.init` 啟動碼

## 使用方式

轉譯單一檔案：

```powershell
python vm_translator\vm_translator.py 07\StackArithmetic\SimpleAdd\SimpleAdd.vm
```

指定輸出：

```powershell
python vm_translator\vm_translator.py 07\StackArithmetic\SimpleAdd\SimpleAdd.vm -o SimpleAdd.asm
```

轉譯整個專案目錄：

```powershell
python vm_translator\vm_translator.py 08\FunctionCalls\FibonacciElement
```

執行測試：

```powershell
python -m unittest vm_translator.test_vm_translator
```
