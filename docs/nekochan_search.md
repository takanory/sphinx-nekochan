# Suggest emoji by meaning {nekochan}`miteru-nya`

Type a sentence, and Nekochan emojis close to its meaning are suggested.
You can use many languages, such as English, Japanese, Chinese, and Spanish.
Click an emoji image to copy its markup in Markdown or reStructuredText.

文章を入力すると、近い意味のネコチャン絵文字を提案します。
日本語、英語、中国語、スペイン語など、さまざまな言語で入力できます。
絵文字の画像をクリックすると、MarkdownまたはreStructuredTextでの書き方をコピーします。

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
  <fieldset aria-label="Syntax to copy">
    <label><input type="radio" name="syntax" value="md" checked> Markdown</label>
    <label><input type="radio" name="syntax" value="rst"> reStructuredText</label>
  </fieldset>
  <p class="nekochan-search-status" role="status"></p>
  <progress aria-label="Loading the search model" hidden></progress>
  <ul class="nekochan-search-results"></ul>
</form>
<script type="module" src="_static/nekochan_search.js"></script>
```

````{tip}
Type a sentence, and Nekochan emojis that match its meaning are suggested.
Click an emoji to copy its markup.

文章を入力すると、その文章の意味にあったネコチャン絵文字が提案されます。
絵文字をクリックすると、書き方をコピーできます。

```{image} images/nekochan-suggest.gif
:alt: Typing "I'm so sleepy", clicking nemui-nya to copy its markup, and typing in Japanese, Chinese, and Spanish
:width: 70%
```
````
`````

````{only} not builder_html
The search is available in the [HTML documentation](https://sphinx-nekochan.readthedocs.io/nekochan_search.html).
````
