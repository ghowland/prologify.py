# Static files for offline use

Download CDN files here for --no-cdn mode:

  curl -o datastar.js https://cdn.jsdelivr.net/gh/starfederation/datastar@v1.0.5/bundles/datastar.js
  curl -o echarts.min.js https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js

For Tailwind, either use the CDN script or generate a CSS file:

  npx tailwindcss -o styles.css --minify

Then run:

  prologify serve --no-cdn
  