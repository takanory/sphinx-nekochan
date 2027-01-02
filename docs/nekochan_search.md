# Suggest emoji by meaning {nekochan}`miteru-nya`

Find Nekochan emojis that match the meaning of your sentence, in many languages.

さまざまな言語の文章から、意味の合うネコチャン絵文字を探せます。

`````{only} builder_html
```{warning}
The first search downloads about 140 MB (the model and its runtime) from Hugging Face and jsDelivr.
The search runs in your browser, and the text you type is not sent anywhere.

初回の検索時に、Hugging FaceとjsDelivrから約140MB（モデルと実行用のプログラム）をダウンロードします。
検索はブラウザの中で行われ、入力した文章が外部に送信されることはありません。
```

```{raw} html
<link rel="stylesheet" href="_static/nekochan_search.css">
<form id="nekochan-search" role="search">
  <input type="search" aria-label="Sentence" placeholder="I'm so sleepy / とても眠い / 好想睡觉 / Estoy muy somnoliento" autocomplete="off">
  <p class="nekochan-search-status" role="status"></p>
  <progress aria-label="Loading the search model" hidden></progress>
  <ul class="nekochan-search-results"></ul>
</form>
<script type="module" src="_static/nekochan_search.js"></script>
```

````{tip}
Type a sentence in English, Japanese, Chinese, Spanish, or many other languages, and up to 10 emojis are suggested.
Click an emoji to copy its name.

日本語、英語、中国語、スペイン語など、さまざまな言語で文章を入力すると、絵文字を最大10個提案します。
絵文字をクリックすると、名前をコピーできます。

```{image} images/nekochan-suggest.gif
:alt: Typing "I'm so sleepy", clicking nemui-nya to copy its name, and typing in Japanese, Chinese, and Spanish
:width: 70%
```
````
`````

````{only} not builder_html
The search is available in the [HTML documentation](https://sphinx-nekochan.readthedocs.io/nekochan_search.html).
````
