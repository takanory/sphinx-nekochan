# Suggest emoji by meaning {nekochan}`miteru-nya`

Type a feeling or a situation in English or Japanese, and the closest Nekochan emojis are suggested.
Click an emoji image to copy its markup in Markdown or reStructuredText.

気持ちや状況を日本語または英語で入力すると、近い意味のネコチャン絵文字を提案します。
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
  <input type="search" aria-label="Feeling or situation" placeholder="I'm so sleepy / とても眠い" autocomplete="off">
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
:alt: Typing "I'm so sleepy" and clicking nemui-nya to copy its markup
:width: 70%
```
````
`````

````{only} not builder_html
The search is available in the [HTML documentation](https://sphinx-nekochan.readthedocs.io/nekochan_search.html).
````
