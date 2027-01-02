# Manual filters against the briefs

Read 2026-12-23, 18:25 to 18:29 America/Toronto, in a headless browser with no account and no cookies kept between sessions. Pages were opened and some filter panels were opened. **No brief value was typed and no search was submitted.** Several pages show their default inventory on load; none of it was saved.

| Service | Entry point read | Controls seen | What the briefs need that was not seen |
|---|---|---|---|
| Chimney | https://chimney.ai/properties | Save search, saved searches, updates and alerts, cards/map, Like, Maybe, Compare, chat box | No filter panel found on this page |
| Tepian | https://tepian.ai/listings (Filters opened) | Buy/Rent, keywords, property type and style, price min/max, bedrooms (Studio, 1, 2, 3+), parking 1+/2+/3+, maximum maintenance fee, elevator, ensuite laundry, pet friendly, city, save listing | Transit distance, commute time, step-free access, total monthly cost |
| PropSmart | https://propsmart.ca/properties | Buy/Rent, type, price bands (Under $500K, $500K to $1M, ...), beds, sort | Exact price ceiling, parking, transit, access |
| Dibz | https://dibz.ca/map | Buy/Rent, price, beds and baths, home type, More filters, save search, sort | "More filters" could not be opened, so parking and others are unverified |
| aily | https://www.aily.ca/ | Buy/Rent/Sell, location, type, price bands, beds, Create alert | Parking, transit, access (search page not opened) |
| Summitly | https://www.summitly.ca/map | Buy/Rent/Sold/Leased, price, beds, baths, type, price rating, More, save search and alerts | "More" not opened; results did not load in this browser |
| HouseSigma | https://housesigma.com/on/map/ | Sale status, property type, price range, Active/Sold/De-listed, More | "More" not opened; sold details ask for sign-in |
| HouseMe.ai | https://houseme.ai/homes | City pages; no filter panel. Its structured MCP tool takes location, price, beds, baths, type | Parking, transit. The tool schema says `keywords` is accepted but not applied as a filter |

Not readable here: Zoocasa (HTTP 403 in the browser), liv.rent (human check), Zolo, REALTOR.ca, Rentals.ca, Valery (HTTP 403 to a plain request), Zumper and PadMapper (their home pages, https://www.zumper.com/ and https://www.padmapper.com/, answered a plain request with HTTP 200 and a page titled "Client Challenge"; their search pages were not tried). None of these blocks was worked around.

One page, https://houseme.ai/results, was also opened and not read. HouseMe's robots.txt asks crawlers not to fetch it.
