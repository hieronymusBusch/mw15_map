"""
Scrape the list of businesses from businessforafairminimumwage.org/Federal/Signers15
and save to data/businesses.xlsx.

HTML structure per entry:
  <p>
    <strong>Name</strong>, Title, <a href="...">Business Name</a>
    <br/>
    City, ST
  </p>
"""
import requests
import pandas as pd
from bs4 import BeautifulSoup

URL = "https://www.businessforafairminimumwage.org/Federal/Signers15"


def parse_entry(tag):
    """Return (signer_name, title, business_name, city, state) from a <p> tag, or None."""
    # Must contain a <br> to split header from location
    if not tag.find("br"):
        return None
    # Must contain a <strong> for the signer name
    strong = tag.find("strong")
    if not strong:
        return None

    signer_name = strong.get_text(strip=True)

    # Split tag content at <br>: everything before <br> is "header", after is "location"
    parts = str(tag).split("<br/>", 1)
    if len(parts) < 2:
        return None

    location_raw = BeautifulSoup(parts[1], "html.parser").get_text(strip=True).rstrip("</p>").strip()
    # location_raw: "City, ST" or "<span>City, ST</span>" etc. — already plain text after parse
    location_raw = location_raw.replace("</p>", "").strip()
    if "," not in location_raw:
        return None
    loc_parts = [x.strip() for x in location_raw.rsplit(",", 1)]
    city, state = loc_parts[0], loc_parts[1]
    if len(state) > 3:  # not a state abbreviation
        return None

    # Extract title and business from the header part
    header_soup = BeautifulSoup(parts[0], "html.parser")
    header_text = header_soup.get_text(separator="|", strip=True)
    # Remove the signer name from the front
    after_name = header_text.replace(signer_name, "", 1).lstrip("|,  ")
    # The remaining text is "Title, Business Name" or just "Business Name"
    if "," in after_name:
        comma_idx = after_name.index(",")
        title = after_name[:comma_idx].strip()
        business_name = after_name[comma_idx + 1:].strip().lstrip("|").strip()
    else:
        title = ""
        business_name = after_name.strip().lstrip("|").strip()

    # Also grab business URL if present
    a_tag = BeautifulSoup(parts[0], "html.parser").find("a")
    business_url = a_tag["href"] if a_tag and a_tag.has_attr("href") else ""

    return {
        "signer_name": signer_name,
        "title": title,
        "business_name": business_name,
        "city": city,
        "state": state,
        "business_url": business_url,
    }


def scrape():
    resp = requests.get(URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    main = soup.find("main")

    rows = []
    for p in main.find_all("p"):
        result = parse_entry(p)
        if result:
            rows.append(result)

    df = pd.DataFrame(rows)
    df.to_excel("data/businesses.xlsx", index=False)
    print(f"Saved {len(df)} rows to data/businesses.xlsx")
    print(df.head(10).to_string())
    return df


if __name__ == "__main__":
    scrape()
