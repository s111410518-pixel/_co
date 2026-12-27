# nand2tetris 第 12章作業系統設計與運作原理

本章實作的是 Hack 平台的基本作業系統（Operating System, OS）。它不是執行在獨立處理器上的大型作業系統，而是一組以 Jack 語言撰寫的標準函式庫，負責在 VM 程式與 Hack 硬體之間提供基本的記憶體、數學、文字、鍵盤、螢幕及執行控制服務。

作業系統的主要目標是讓上層 Jack 程式不需要直接處理 RAM 位址、螢幕記憶體映射或鍵盤暫存器，而是透過類別方法完成所需操作。

## 一、整體架構

第 12章可分為八個核心類別：

| 類別 | 負責功能 |
|---|---|
| [Array](../12/Array.jack) | 動態建立與釋放陣列 |
| [Memory](../12/Memory.jack) | 直接記憶體存取與 heap 記憶體配置 |
| [Math](../12/Math.jack) | 乘法、除法、平方根、最大值、最小值與絕對值 |
| [String](../12/String.jack) | 字串儲存、字元操作及字串與整數轉換 |
| [Screen](../12/Screen.jack) | 點、線、矩形與圓形繪製 |
| [Output](../12/Output.jack) | 固定字型文字輸出與游標管理 |
| [Keyboard](../12/Keyboard.jack) | 讀取鍵盤狀態與文字、整數輸入 |
| [Sys](../12/Sys.jack) | 系統初始化、等待、停止與錯誤處理 |

這些類別形成以下使用關係：

```text
Jack 應用程式
    |
    +--> Array / String / Output / Keyboard
    |       |             |          |
    |       +-------------+----------+--> Memory
    |
    +--> Math ----> Memory
    |
    +--> Screen --> Memory / Math
    |
    +--> Sys --> 所有 OS 類別的初始化與錯誤處理
```

其中，Jack 編譯器會把：

- `*` 編譯為 `Math.multiply`
- `/` 編譯為 `Math.divide`
- `Array.new(size)` 編譯為呼叫 `Memory.alloc`
- 物件或陣列釋放編譯為呼叫 `Memory.deAlloc`

因此，作業系統與編譯器共同完成高階語言到底層 VM 指令的服務。

## 二、Hack 平台的記憶體位址配置

Hack 電腦共有 32768 個 16 位元 RAM word，主要位址區域如下：

| 區域 | 位址 | 用途 |
|---|---:|---|
| Stack | 256–2047 | VM 執行堆疊 |
| Heap | 2048–16383 | 動態記憶體配置 |
| Screen | 16384–24575 | 螢幕記憶體映射 |
| Keyboard | 24576 | 鍵盤記憶體映射 |

記憶體配置器不需要讀寫實體硬體檔案，只要透過 Jack 陣列操作及 `peek`／`poke`，就能直接讀寫指定的 RAM 位址。

例如設計：

```jack
static Array ram;
let ram = 0;
let ram[address] = value;
```

時，陣列基底位址為 0，因此 `ram[address]` 就會直接對應 `RAM[address]`。

## 三、Memory：記憶體與 heap 配置

`Memory.jack` 提供四項核心功能：

1. `peek(address)`：讀取 RAM 指定位址。
2. `poke(address, value)`：寫入 RAM 指定位址。
3. `alloc(size)`：配置連續的記憶體區塊。
4. `deAlloc(object)`：釋放已配置的區塊。

### 3.1 heap 初始化

本實作把 heap 設定為：

```text
heapBase = 2048
heapEnd  = 16384
```

`Memory.init()` 建立一個長度為 14336 的空閒區塊串列：

```text
word 0: 區塊總長度
word 1: 下一個空閒區塊位址，0 表示串列結束
word 2..: 可供配置的記憶體
```

初始時整個 heap 是唯一的空閒區塊。

### 3.2 alloc 配置流程

`alloc(size)` 依序執行：

1. 若 `size` 為負數，呼叫 `Sys.error(5)`。
2. 若 `size` 為 0，將大小調整為 1。
3. 為已配置區塊預留 1 個 header word，所以實際請求為 `size + 1`。
4. 沿著 `freeList` 尋找第一個容量足夠的區塊。
5. 若空閒區塊剛好足夠，直接從串列移除。
6. 若剩餘空間較大，將區塊切割成已配置區塊與較小的空閒區塊。
7. 回傳已配置區塊後方的起始位址。

已配置區塊的一般格式為：

```text
word -1: 區塊長度 header
word  0: 使用者可存取的第一個 word
```

呼叫者取得的是使用者資料起始位址，而不是 header 位址。

### 3.3 deAlloc 回收流程

`deAlloc(object)` 將使用者指標往前移動 1 個 word，取得配置區塊的 header，並把該區塊插入空閒串列的開頭。

此實作採用簡單的首次適配策略與 `freeList` 前端插入方式。每次釋放後，區塊可再次被 `alloc` 使用，但長期執行可能產生外部碎片。

### 3.4 Array 與 Memory 的關係

`Array.new(size)` 直接呼叫 `Memory.alloc(size)`；`array.dispose()` 呼叫 `Memory.deAlloc(this)`。因此陣列只是 heap 記憶體區塊的型別化介面。

## 四、Math：不使用硬體乘除指令的數學運算

Hack 平台沒有乘法與除法指令，Jack 編譯器也會把：

- `x * y` 轉成 `Math.multiply(x, y)`
- `x / y` 轉成 `Math.divide(x, y)`

### 4.1 乘法

`Math.multiply()` 使用二進位位元相加：

1. 從低位元到高位元檢查 `y` 的第 `i` 位元。
2. 若該位元為 1，將目前的 `shiftedX` 加到結果。
3. 每一輪將 `shiftedX` 左移一位，亦即乘以 2。
4. 最多執行 16 輪。

這可以避免直接重複執行與 `x` 大小相同的加法，時間複雜度為 O(n)，其中 n 是 16 位元的位元數。

### 4.2 除法

`Math.divide()` 先取被除數與除數的絕對值，再執行正整數除法。最後依兩個輸入的正負號決定商的正負號。

目前實作使用累減方式：

```text
while 被除數 >= 除數：
    被除數 -= 除數
    商 += 1
```

它能處理課程測試中的正負數與 16 位元範圍，但不適合以效能為目標的大規模運算。

### 4.3 平方根

`Math.sqrt(x)` 逐步測試候選根：

1. 從 2^7 到 2^0 共 8 個位元。
2. 嘗試把候選根的某一位元設為 1。
3. 若候選根的平方仍不超過 `x`，保留該位元。
4. 最後得到不大於 √x 的整數根。

此演算法利用二分位元搜尋，無須直接依賴浮點數。

其餘 `max`、`min` 與 `abs` 則透過簡單比較與符號處理完成。

## 五、Screen：螢幕記憶體映射繪圖

Hack 螢幕解析度為：

- 256 列
- 512 欄
- 共 131072 像素

螢幕使用 8192 個 16 位元 word 表示：

```text
word = 32 * y + (x / 16)
bit  = x % 16
```

螢幕起始位址為 `16384`。每個 word 包含同一列中的 16 個連續像素。

### 5.1 drawPixel

`drawPixel(x, y)`：

1. 檢查座標是否超出螢幕範圍。
2. 計算對應的 RAM word。
3. 計算該像素在 word 中的位元遮罩。
4. 依目前顏色使用 OR 或 AND 設定像素。

### 5.2 drawLine

`drawLine()` 根據水平與垂直位移量，分別處理較平坦與較陡直的直線。對每個繪製點呼叫 `drawPixel()`，並使用符號與誤差值決定下一個座標。

### 5.3 drawRectangle 與 drawCircle

- `drawRectangle()` 先將座標正規化，再逐列呼叫水平線繪製。
- `drawCircle()` 逐一計算每條水平線段，利用畢氏定理取得圓在該高度上的半寬。

這些繪圖方法都以像素為最小操作單位，沒有直接呼叫硬體繪圖指令。

## 六、String：動態字元序列

`String` 是以字元陣列儲存的物件，包含：

- 字元陣列 `chars`
- 目前字串長度 `lengthValue`
- 最大容量 `maxLengthValue`

主要方法包括：

| 方法 | 功能 |
|---|---|
| `new(maxLength)` | 建立指定容量的字串 |
| `length()` | 回傳目前字元數 |
| `charAt(j)` | 取得第 j 個字元 |
| `setCharAt(j,c)` | 修改指定位置的字元 |
| `appendChar(c)` | 在字串尾端加入字元 |
| `eraseLastChar()` | 刪除最後一個字元 |
| `intValue()` | 將數字字串轉成整數 |
| `setInt(value)` | 將整數轉成字串 |

字串常數會由 Jack 編譯器轉成：

```text
String.new(length)
String.appendChar(...)
```

因此字串在 VM 層也是透過物件與方法處理，不是硬體原生字串型別。

## 七、Output：文字到像素的轉換

`Output` 維護一個 64 欄、23 列的文字游標：

- 每格寬度為 8 像素
- 每格高度為 11 像素
- 顯示網格為 64 × 23

文字字型由 `charMaps` 保存，每個字元為長度 11 的 bitmap 陣列。

輸出流程為：

1. `getMap(c)`取得字元的 11 列 bitmap。
2. 計算游標對應的螢幕座標。
3. 每個 bitmap bit 若為 1，於對應位置繪製黑色。
4. 若為 0，繪製白色以避免殘留。
5. 游標向右移動一格；列尾會換列。

`printInt()` 先呼叫 `String.setInt()`，再由 `printString()`逐字輸出。

## 八、Keyboard：鍵盤輸入

Hack 鍵盤映射位址固定為 `24576`：

- 該位址為 0：沒有按鍵
- 該位址為非 0：對應目前按下的鍵或特殊鍵

### keyPressed

`keyPressed()` 直接讀取 `RAM[24576]`，不等待輸入。

### readChar

`readChar()` 等待鍵盤由 0 變為非 0，再等待按鍵釋放，最後回傳鍵值並呼叫 `Output.printChar()`回顯。

### readLine

`readLine(message)`：

1. 顯示提示訊息。
2. 重複呼叫 `readChar()`讀取字元。
3. 接到換行時結束並回傳字串。
4. 接到退格鍵時刪除字串尾端及畫面上的字元。

### readInt

`readInt(message)` 呼叫 `readLine()`取得字串，再交給 `String.intValue()`轉成整數。

## 九、Sys：系統啟動、等待與錯誤

VM 程式通常會從 `Sys.init` 開始執行。

初始化順序為：

```text
Memory.init
Math.init
Screen.init
Output.init
Keyboard.init
Main.main
Sys.halt
```

順序的重要性在於：

- `Memory.init()` 必須最先執行，其他類別才能配置物件或陣列。
- `Math.init()` 初始化 2 的次方表。
- `Screen.init()` 設定螢幕記憶體與預設顏色。
- `Output.init()` 初始化字型與游標。
- `Keyboard.init()` 只需建立鍵盤服務介面。
- 最後執行應用程式的 `Main.main()`。

`Sys.wait(duration)` 使用巢狀迴圈模擬毫秒等待。它沒有硬體定時器，只能透過 CPU 執行延遲估算時間。

`Sys.halt()` 進入無窮迴圈停止執行。

`Sys.error(errorCode)` 顯示 `ERR` 加錯誤碼，之後停止程式。錯誤碼可用來區分非法位址、記憶體不足、字串長度及繪圖參數等問題。

## 十、程式執行流程

完整執行路徑如下：

```text
Jack 原始碼
    -> Jack Compiler
    -> VM 指令
    -> VM Translator
    -> Hack Assembly
    -> Assembler
    -> 16-bit 機器碼
    -> CPU / ROM / Memory
```

程式進入後：

1. VM 或硬體將程式計數器指向 `Sys.init`。
2. `Sys.init` 初始化作業系統類別。
3. `Main.main` 執行應用程式邏輯。
4. 應用程式呼叫 OS 類別。
5. OS 類別讀寫記憶體映射、記憶體堆積或暫存器。
6. 程序結束後呼叫 `Sys.halt`。

## 十一、常見錯誤與除錯重點

| 類型 | 常見原因 | 除錯重點 |
|---|---|---|
| 記憶體配置失敗 | heap 被耗盡、區塊切割錯誤或釋放重複 | 檢查 freeList、配置大小與 header |
| 陣列越界 | 讀寫超過配置大小 | 檢查 length 與使用者索引 |
| 字串長度錯誤 | 未處理 0 長度或超過容量 | 檢查 maxLength 與 length |
| 螢幕座標錯誤 | 繪製超出 512 × 256 範圍 | 檢查邊界與 word/bit 計算 |
| 除法或平方根錯誤 | 負數或 16 位元溢位 | 檢查絕對值、乘法與位元範圍 |
| 鍵盤輸入重複 | 沒有等待按鍵釋放 | 將 0 與非 0 狀態分成兩段處理 |
| 程序無法停止 | 忘記呼叫 Sys.halt 或輸入迴圈錯誤 | 確認 Main 與 Sys.init 的控制流程 |

## 十二、設計總結

nand2tetris 作業系統的核心設計原則是「以有限資源提供基本抽象」：

- `Memory` 提供 heap 與直接記憶體存取。
- `Array` 提供可配置的連續資料區塊。
- `Math` 以位元運算補足缺少的乘除硬體指令。
- `Screen` 將螢幕記憶體映射轉換為繪圖 API。
- `Output` 將游標與字型 bitmap 轉換為文字。
- `Keyboard` 將記憶體映射鍵盤狀態轉換為字元與字串輸入。
- `String` 提供字元序列與整數轉換。
- `Sys`負責 OS 啟動、等待與錯誤控制。

這套作業系統刻意實作在沒有虛擬記憶體、行程排程、檔案系統或硬體中斷的環境中。它證明了一個作業系統最基本的角色不一定是提供大型伺服器功能，而是：

1. 管理有限硬體資源。
2. 隱藏記憶體與裝置細節。
3. 提供應用程式可重複使用的服務介面。
4. 統一初始化、錯誤處理與執行控制。

## 參考資料

- [nand2tetris 第 12章範例與實作](https://github.com/ccc115a/co/tree/main/nand2tetris/12)
- [nand2tetris 第 12章 Memory 說明參考](https://github.com/ccc115a/co/blob/main/nand2tetris/12/Memory.jack.md)
- [課程第 12章作業規格](https://drive.google.com/file/d/137PiYjt4CAZ3ROWiD0DJ8XMUbMM0_VHR/view)
