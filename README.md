# Art by Priti

A portfolio website showcasing the artistic works of Priti, built using Hugo static site generator with the Gallery theme. The site features various collections of artwork including acrylic paintings, oil paintings, and mixed media works.

## 🎨 Collections

The portfolio includes various art collections:
- Acrylic on Canvas
- Acrylic and Oil on Canvas
- Acrylic with Texture
- Oil on Canvas
- Water Color on Paper
- Mosaic
- Mixed Media Works

## 🛠 Technical Stack

- **Static Site Generator**: [Hugo](https://gohugo.io/)
- **Theme**: [Gallery Theme](https://github.com/nicokaiser/hugo-theme-gallery/)
- **Hosting**: GitHub Pages
- **CI/CD**: GitHub Actions

## 🚀 Local Development

### Prerequisites

1. Install [Hugo Extended](https://gohugo.io/installation/) (version 0.123.0 or later)
2. Git

### Setup

1. Clone the repository:
   ```bash
   git clone git@github.com:vivekanandba/artbypriti.git
   cd artbypriti
   ```

2. Start the Hugo development server:
   ```bash
   hugo server -D
   ```

3. View the site at: `http://localhost:1313/`

## 📝 Content Management

The site content is now organized in a flat structure for easier management:

```
content/
├── about/
├── apple-with-dots/
├── banana/
├── dragon-fruit/
├── ... (other artwork folders)
```

- Each artwork is stored in its own directory directly under `content/` (except for `about/`).
- Each artwork folder contains:
  - `index.md`: Metadata, description, and front matter (including the `categories` field for Hugo taxonomy)
  - Image files in various resolutions
- The `categories` field in the front matter is used by Hugo's taxonomy system to group and display artworks by category.

**Note:** The previous nested category folders (e.g., `acrylic-on-canvas/`, `oil-on-canvas/`) have been removed in favor of this flat structure. Each category still has its own page via Hugo taxonomy (`/categories/mosaic/`); there is no `/categories/` index page.

## 🔄 Deployment

The site is automatically deployed to GitHub Pages using GitHub Actions when changes are pushed to the main branch. The deployment workflow:

1. Builds the Hugo site
2. Minifies the output
3. Deploys to GitHub Pages

## 🌐 Domain Configuration

To use a custom domain:

1. Add your domain in GitHub repository settings under Pages
2. Configure your DNS with the following records:
   ```
   Type  Name   Value
   A     @      185.199.108.153
   A     @      185.199.109.153
   A     @      185.199.110.153
   A     @      185.199.111.153
   CNAME www    vivekanandba.github.io
   ```

## 🗄 Legacy migration files

The old WordPress site and the five WordPress → Hugo migration snapshots used to live in
`legacy/`. They were 1.38 GB of the repository and no build step read them, so they were removed
from the working tree — **but nothing was deleted from history.**

Browse them any time at
**[github.com/vivekanandba/artbypriti/tree/legacy-archive/legacy](https://github.com/vivekanandba/artbypriti/tree/legacy-archive/legacy)**,
or restore them locally with:

```bash
git restore --source=legacy-archive -- legacy/
```

See [docs/legacy-archive.md](docs/legacy-archive.md) for the full inventory and more retrieval
options.

## 📄 License

All artwork and images are copyrighted by Priti. The website code is available under the MIT license.

## 🤝 Contributing

For technical issues or suggestions:
1. Create an issue
2. Fork the repository
3. Create a pull request

For content updates, please contact the site owner directly.

## 📞 Contact

For inquiries about the artwork or the artist, please use the contact form on the website.
