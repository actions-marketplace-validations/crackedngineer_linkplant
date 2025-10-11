#!/usr/bin/env python3
import yaml
import os
import sys
import re
from pathlib import Path
from jinja2 import Template
from datetime import datetime
from xml.etree.ElementTree import Element, SubElement, tostring
from jinja2 import Environment, FileSystemLoader

# Read environment variables
CONFIG_FILE = os.getenv("CONFIG_FILE", "linkplant.config.yml")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "dist")
GEN_SITEMAP = os.getenv("GEN_SITEMAP", "true").lower() == "true"
GEN_RSS = os.getenv("GEN_RSS", "true").lower() == "true"
GEN_ROBOTS = os.getenv("GEN_ROBOTS", "true").lower() == "true"


def log(message, level="INFO"):
    """Colored logging"""
    colors = {
        "INFO": "\033[36m",  # Cyan
        "SUCCESS": "\033[32m",  # Green
        "WARNING": "\033[33m",  # Yellow
        "ERROR": "\033[31m",  # Red
    }
    reset = "\033[0m"
    print(f"{colors.get(level, '')}{message}{reset}")


def load_data(file_path):
    """Load YAML configuration"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        log(f"✅ Loaded configuration from {file_path}", "SUCCESS")
        return data
    except Exception as e:
        log(f"❌ Error loading {file_path}: {e}", "ERROR")
        sys.exit(1)


def generate_favicon_tags(base_url, image):
    """Generate favicon meta tags"""
    return f"""
    <link rel="icon" type="image/x-icon" href="{base_url}/{image}">
    <link rel="apple-touch-icon" href="{base_url}/{image}">
    """


def generate_json_ld(data):
    """Generate JSON-LD structured data for SEO"""
    import json

    json_ld = {
        "@context": "https://schema.org",
        "@type": "Person",
        "name": data["name"],
        "description": data.get("description", ""),
        "image": f"{data['base_url']}/{data['image']}",
        "url": data["base_url"],
    }

    # Add social links
    social_urls = []
    for section in data.get("sections", []):
        if section.get("title", "").lower() in ["links", "social", "social links"]:
            for item in section.get("items", []):
                if item.get("url"):
                    social_urls.append(item["url"])

    if social_urls:
        json_ld["sameAs"] = social_urls

    return (
        f'<script type="application/ld+json">{json.dumps(json_ld, indent=2)}</script>'
    )


def generate_rss_feed(data):
    """Generate RSS feed"""

    rss = Element("rss", version="2.0")
    channel = SubElement(rss, "channel")

    SubElement(channel, "title").text = data["name"]
    SubElement(channel, "link").text = data["base_url"]
    SubElement(channel, "description").text = data.get("description", "")
    SubElement(channel, "lastBuildDate").text = datetime.now().strftime(
        "%a, %d %b %Y %H:%M:%S GMT"
    )

    for section in data.get("sections", []):
        for item in section.get("items", []):
            if item.get("url") and not item.get("embed_url"):
                rss_item = SubElement(channel, "item")
                SubElement(rss_item, "title").text = item.get("title", "")
                SubElement(rss_item, "link").text = item.get("url", "")
                SubElement(rss_item, "description").text = item.get("description", "")

    return tostring(rss, encoding="unicode")


def generate_sitemap(data):
    """Generate XML sitemap"""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>{data['base_url']}</loc>
    <lastmod>{datetime.now().strftime('%Y-%m-%d')}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>
</urlset>"""


def generate_robots(data):
    """Generate robots.txt"""
    return f"""User-agent: *
Allow: /
Sitemap: {data['base_url']}/sitemap.xml
"""


def get_template_dir():
    """Get the templates directory from action repo."""

    action_path = os.environ.get("GITHUB_ACTION_PATH")

    if action_path:
        return os.path.join(action_path, "templates")

    # Fallback: relative to this script
    return "templates"


def generate_html(data):
    """Generate HTML from template file"""

    # Prepare data
    total_items = sum(
        len(section.get("items", [])) for section in data.get("sections", [])
    )
    data["total_items"] = total_items
    data["build_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data["favicon_tags"] = generate_favicon_tags(
        data.get("base_url", ""), data.get("image", "")
    )
    data["json_ld"] = generate_json_ld(data)

    template_dir = get_template_dir()

    print(f"📁 Looking for templates in: {template_dir}")

    if not os.path.exists(template_dir):
        raise FileNotFoundError(
            f"Templates directory not found: {template_dir}\n"
            f"Current working directory: {os.getcwd()}"
        )

    # Load template from templates folder
    env = Environment(loader=FileSystemLoader(template_dir))
    template = env.get_template("index.html.j2")
    return template.render(**data)


def main():
    """Main execution function"""
    log("🚀 Profile Page Generator", "INFO")
    log(f"📁 Config: {CONFIG_FILE}", "INFO")
    log(f"📂 Output: {OUTPUT_DIR}", "INFO")

    # Load configuration
    data = load_data(CONFIG_FILE)

    # Create output directory
    dist_dir = Path(OUTPUT_DIR)
    dist_dir.mkdir(exist_ok=True, parents=True)
    log(f"✅ Created output directory: {OUTPUT_DIR}", "SUCCESS")

    # Copy images folder from action repository
    log("🖼️  Copying images folder from action repository...", "INFO")

    source_images = Path("images")
    dest_images = dist_dir / "images"

    if source_images.exists() and source_images.is_dir():
        # Remove existing images folder if it exists
        if dest_images.exists():
            import shutil
            shutil.rmtree(dest_images)
        
        # Copy images folder
        import shutil
        shutil.copytree(source_images, dest_images)
        
        # Count images copied
        image_files = [f for f in dest_images.iterdir() if f.is_file()]
        log(f"✅ Copied {len(image_files)} images from action repo to {dest_images}", "SUCCESS")
    else:
        log(f"⚠️  Images folder not found: {source_images}", "WARNING")
        

    # Generate HTML
    log("🔨 Generating HTML...", "INFO")
    html_content = generate_html(data)
    html_file = dist_dir / "index.html"
    with open(html_file, "w", encoding="utf-8") as f:
        f.write(html_content)
    log(f"✅ HTML generated: {html_file}", "SUCCESS")

    # Generate optional files
    if GEN_SITEMAP:
        log("🗺️  Generating sitemap...", "INFO")
        sitemap_content = generate_sitemap(data)
        sitemap_file = dist_dir / "sitemap.xml"
        with open(sitemap_file, "w", encoding="utf-8") as f:
            f.write(sitemap_content)
        log(f"✅ Sitemap generated: {sitemap_file}", "SUCCESS")

    if GEN_RSS:
        log("📡 Generating RSS feed...", "INFO")
        rss_content = generate_rss_feed(data)
        rss_file = dist_dir / "rss.xml"
        with open(rss_file, "w", encoding="utf-8") as f:
            f.write(rss_content)
        log(f"✅ RSS feed generated: {rss_file}", "SUCCESS")

    if GEN_ROBOTS:
        log("🤖 Generating robots.txt...", "INFO")
        robots_content = generate_robots(data)
        robots_file = dist_dir / "robots.txt"
        with open(robots_file, "w", encoding="utf-8") as f:
            f.write(robots_content)
        log(f"✅ robots.txt generated: {robots_file}", "SUCCESS")

    # Summary
    log("\n" + "=" * 50, "SUCCESS")
    log("🎉 Build Complete!", "SUCCESS")
    log(f"📊 Sections: {len(data.get('sections', []))}", "INFO")
    log(f"📋 Items: {data.get('total_items', 0)}", "INFO")
    log(f"📁 Output: {OUTPUT_DIR}/", "INFO")
    log("=" * 50 + "\n", "SUCCESS")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"❌ Build failed: {e}", "ERROR")
        sys.exit(1)
