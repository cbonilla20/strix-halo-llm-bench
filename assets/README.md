# Assets

- `social-preview.png`: the repository's social preview (1280×640), uploaded in **Settings → General → Social preview**.
  Its source is `social-preview.html`; the numbers come from the README overview table, so update them by hand
  when it changes, then render it with Chrome:

  ```bash
  cd assets && "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --hide-scrollbars \
    --window-size=1280,640 --virtual-time-budget=5000 --screenshot=social-preview.png "file://$PWD/social-preview.html"
  ```
