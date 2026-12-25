"""Lakeshore Outfitters: the words around the numbers.

Policy documents, product descriptions, ticket and review sentences. All prose is written for
this project: no real customer, no real company. `shop.py` turns these parts into rows.

- `document_rows()`   nine documents; D09 is an old version of D01, kept on purpose as a trap
- `chunk_rows()`      the same documents cut at their headings
- `build_pdf()`       a small text-only PDF, written by hand, so nothing has to be installed
"""

import textwrap

PRODUCT_DESCRIPTIONS = {
    "P001": "A two-person, three-season tent with a single hubbed pole that pitches in a few minutes. "
            "The full-coverage rainfly and taped floor seams keep out sustained rain. Packs into a bag "
            "the size of a loaf of bread.",
    "P002": "The family version of the Ridgeline: room for four sleepers and a vestibule deep enough "
            "for boots and packs. Two doors, so nobody climbs over anybody at night.",
    "P003": "A down sleeping bag for cool nights at camp, with a draft collar and a full-length zipper. "
            "It compresses small and lofts back quickly once unpacked. Store it loose, not in its stuff sack.",
    "P004": "A single-burner stove that screws onto standard threaded gas canisters. The wide pot "
            "supports hold a two-litre pan steady, and the flame control is fine enough to simmer.",
    "P005": "A 40-litre pack for overnight trips and long day hikes. The padded hip belt carries the "
            "load, and a side zipper reaches the main compartment without unpacking from the top.",
    "P006": "A 65-litre pack built for multi-day trips with a full load. The back panel adjusts to "
            "torso length, and the lid comes off to become a small summit bag.",
    "P007": "Aluminium trekking poles, sold as a pair, with lever locks you can work in gloves. "
            "They collapse to fit on the side of a pack and come with mud and snow baskets.",
    "P008": "Leather and mesh hiking boots with a waterproof membrane and a stiff sole for rocky "
            "ground. The ankle support suits loaded hikes. Expect a short break-in period.",
    "P009": "Light trail-running shoes with deep lugs for mud and wet rock. The mesh upper drains "
            "fast after a stream crossing. They are not waterproof, by design.",
    "P010": "A synthetic insulated jacket that stays warm when damp. The hood fits over a climbing "
            "helmet, and the jacket stuffs into its own chest pocket.",
    "P011": "A fully seam-taped rain shell with underarm vents for steep climbs. It is cut to fit "
            "over a fleece and packs small enough to live at the bottom of a daypack.",
    "P012": "A mid-weight fleece for cool mornings and layering under a shell. Flat seams sit "
            "comfortably under pack straps, and it dries quickly after a wash.",
    "P013": "A merino wool base layer that manages moisture and resists odour over several days. "
            "Worn next to the skin, it is the first layer of any cold-weather system.",
    "P014": "Polarised sunglasses with full ultraviolet protection and a wraparound frame for "
            "snow and water glare. They come with a hard case and a retaining cord.",
    "P015": "A 400-lumen headlamp with a red night-vision mode and a lock that stops it turning on "
            "in your pack. It recharges over USB-C and is rated for heavy rain.",
    "P016": "A two-litre hydration bladder with a wide opening for filling and cleaning. The hose "
            "has a bite valve with a shut-off, and it fits the sleeve of both Torrent backpacks.",
    "P017": "A compact first aid kit for small groups on day trips: dressings, blister care, tape, "
            "tweezers and a foil blanket, in a water-resistant pouch with labelled pockets.",
    "P018": "A 20-litre roll-top dry bag made of welded fabric. Three folds and a clip make it "
            "watertight for paddling and river crossings. One shoulder strap is included.",
    "P019": "A stable touring kayak for lakes and slow rivers, with a rear hatch, deck bungees and "
            "an adjustable seat. It tracks straight in a crosswind and suits beginners and day trippers.",
    "P020": "A two-piece touring paddle with a fibreglass shaft and an adjustable feather angle. "
            "Drip rings keep your hands dry. Matched in length to the Lakeshore Touring Kayak.",
}

DOCUMENTS = [
    ("D01", "Returns and Refunds Policy", "policy", "returns-and-refunds.md", "2026-01-05", """
# Returns and Refunds Policy

This policy explains how to send an item back to Lakeshore Outfitters and how you get your money back. It applies to every order placed on our website.

## Return window

You can return most items within 30 days of delivery. The item must be unused and still have its tags attached, and it should come back in its original packaging. The 30 days start on the day the carrier marks your order as delivered, not on the day you placed it.

## How to start a return

Open your order from your account page and choose the item you want to send back. You will need your order ID, which starts with the letter O and is printed on your confirmation email and on the packing slip. We email you a return label. Pack the item, attach the label, and hand the parcel to the carrier named on it. Keep the drop-off receipt until your refund arrives.

## Refunds

Once the item reaches our warehouse we inspect it. We then send your refund to the original payment method within 5–7 business days of receiving the item. If you paid with a gift card, the money goes back onto that gift card. Your bank may need a little longer to show the payment on your statement. We cannot move a refund to a different card or account.

## Used tents and kayaks

Tents and kayaks that have been used outdoors cannot be sold as new. If you have pitched a tent on a trip or put a kayak in the water, you can still return it inside the return window, but you receive store credit only, not a refund to your payment method.

## Final-sale items

Items marked final sale cannot be returned. The final sale label is shown on the product page, in your cart and on your order confirmation, so you always see it before you pay.

## Damaged or wrong items

If something arrives damaged, or is not what you ordered, contact support with your order ID and a photo. We replace the item or refund it in full, and you do not pay to send it back.
"""),
    ("D02", "Shipping and Delivery Policy", "policy", "shipping-and-delivery.md", "2026-01-05", """
# Shipping and Delivery Policy

This policy covers where Lakeshore Outfitters ships, how long delivery takes and what it costs.

## Where we ship

We ship to addresses in the United States only. We do not offer shipping outside the United States, and we cannot hold an order for collection by a freight forwarder. If your address is not accepted at checkout, the order cannot be delivered there.

## Standard shipping

Standard shipping is free on orders over $75. Smaller orders pay a flat shipping fee, which is shown at checkout before you pay. Standard delivery takes 3–5 business days from the day your order leaves our warehouse. Business days are Monday to Friday and do not include public holidays.

## Expedited shipping

If you need your gear sooner, choose expedited shipping at checkout. Expedited delivery takes 2 business days and costs $14.95, whatever the size of the order. Expedited orders are packed ahead of standard ones. The free shipping offer does not apply to expedited delivery.

## Kayaks and freight

Kayaks are too large for parcel carriers. They ship by freight and arrive in 7–10 business days. The freight carrier calls you to agree a delivery day, and an adult must be at the address to receive the kayak and check it before signing. Expedited shipping is not available for kayaks.

## Tracking your order

We send a tracking link by email as soon as your order ships. Tracking can take a day to show its first update. Orders with several items may arrive in more than one parcel, each with its own tracking link.

## Late or missing parcels

If tracking has not moved for several days, or a parcel is marked as delivered and you cannot find it, contact support with your order ID. We open a trace with the carrier and, when the parcel cannot be found, send a replacement or refund the order.
"""),
    ("D03", "Warranty Policy", "policy", "warranty.md", "2026-02-02", """
# Warranty Policy

Lakeshore Outfitters stands behind the gear we sell. This policy explains what our warranty covers, for how long, and how to make a claim.

## What the warranty covers

The warranty covers defects in materials and workmanship: a seam that opens, a buckle that fails, a sole that separates, a pole section that cracks under normal use. It applies to the person who bought the item from us and starts on the day the order was delivered.

## How long it lasts

We give a warranty of 2 years on tents, backpacks and footwear. The hull of the Lakeshore Touring Kayak carries a longer warranty of 5 years, because a hull should outlast everything attached to it. The kayak's seat, hatch cover and deck fittings are not part of the hull.

## What is not covered

Normal wear is not covered. Fabric fades, soles wear down, zippers loosen and hulls pick up scratches: that is gear doing its job. The warranty also does not cover damage from accidents, misuse, alterations, improper storage or repairs made by someone else.

## How to make a claim

Contact support and describe the problem. Claims need the order ID, so have your confirmation email to hand, and send clear photos of the defect and of the whole item. We may ask you to send the item to us for inspection, at our cost.

## What happens next

We review every claim ourselves. If the defect is covered, we repair the item when a repair will last. When it will not, we replace the item with the same model or the closest one we currently sell. A repaired or replaced item keeps the warranty period of the original purchase.
"""),
    ("D04", "Price Match Policy", "policy", "price-match.md", "2026-02-02", """
# Price Match Policy

If you find the same item for less somewhere else shortly after buying it from Lakeshore Outfitters, we refund the difference. This policy sets out when that applies.

## The promise

You can ask for a price match within 14 days of purchase. The 14 days are counted from the date of your order. If your request qualifies, we refund the difference between what you paid and the lower price.

## What qualifies

The lower price must be for an identical item: the same brand, model, size and color as the one you bought. The item must be in stock at an authorized retailer on the day you send your request, and the price must be visible to any shopper, without a membership or a personal coupon.

## What does not qualify

We do not match prices from marketplace sellers, including third-party sellers on large shopping sites, or clearance prices. We also do not match auction sites, open-box or used items, bundle offers, or prices that depend on buying something else.

## How to ask

Contact support with your order ID and a link to the lower price. If the price is in a physical store, send a photo of the shelf label that shows the date. We check that the item is identical and in stock, usually on the same business day.

## How you are paid

We refund the difference to the original payment method. A price match does not change your order, your return window or your warranty. We match the price of each item once.
"""),
    ("D05", "Trailhead Rewards Program", "policy", "trailhead-rewards.md", "2026-03-02", """
# Trailhead Rewards Program

Trailhead Rewards is the loyalty program of Lakeshore Outfitters. It is free to join, and you can sign up from your account page with the email address you already use to shop.

## Earning points

You earn 1 point per dollar you spend on gear. Points are counted on the price of the items after discounts. Shipping fees and taxes do not earn points. Points appear in your account once your order has been delivered. Buying a gift card earns no points; the points are earned when the gift card is spent on gear.

## Redeeming points

The exchange rate is simple: 100 points = $5 off. You redeem points at checkout, in blocks of 100 points, and you can use several blocks on the same order. Points cannot be exchanged for cash or moved to another member.

## When points expire

Points expire after 12 months without a purchase. Every purchase restarts the clock for your whole balance, so an active member never loses points. We email you before any points are due to expire.

## Returns and points

Returns remove the points earned on the returned item. If you have already spent those points, the amount is taken from your refund instead. Points you redeemed on an order that you later return in full are put back in your balance.

## Changes to the program

We may change how points are earned or redeemed. When we do, we tell members by email before the change takes effect, and points you have already earned keep their value until they are used or expire.
"""),
    ("D06", "Tent Care Guide", "guide", "tent-care-guide.md", "2026-03-16", """
# Tent Care Guide

A tent that is looked after lasts for many seasons. Most tents that fail early were packed away wet or cleaned the wrong way. This guide covers the habits that matter.

## After every trip

Dry your tent fully before storing it. Even a tent that looks dry holds moisture in its seams and in the folds of the floor. Pitch it at home or hang it over a line indoors until every part is dry to the touch. A tent stored damp grows mildew, and mildew stains and smells do not come out.

## Cleaning

Never machine wash a tent, and never put one in a dryer. The drum stretches the fabric and strips the waterproof coating. Wash by hand instead, with cold water, a soft sponge and a soap made for outdoor gear. Rinse well and let the tent dry in the shade.

## Seams and coatings

The tape and sealant on the seams wear out before the fabric does. Re-seal seams every 2 seasons, or sooner if you see the tape lifting or water beading along a seam inside the tent. Pitch the tent, clean the seam, apply the sealant on the inside and leave it to cure for a day.

## Storage

Store the tent loosely, in a large breathable bag, in a cool and dry place. The small stuff sack is for carrying, not for storing: tight folds in the same place crack the coating over time. Keep the tent away from direct sunlight, which weakens the fabric.

## Poles, zippers and stakes

Wipe sand and grit off the poles and let the sections slide apart rather than snapping them open. Brush zippers clean and never force a stuck slider. Straighten bent stakes at home, not in the field.
"""),
    ("D07", "Kayak Safety Guide", "guide", "kayak-safety-guide.md", "2026-03-16", """
# Kayak Safety Guide

Flat water looks friendly, and most days it is. The accidents happen on the days that looked the same from the shore. These habits take a few minutes and cover most of the risk.

## Before you launch

Always wear a life jacket, fastened and adjusted, from the moment you step into the boat until you are back on land. A life jacket stowed behind the seat does nothing when you are in the water. Tell someone your route and the time you expect to be back, and tell them when you return.

## Wind and weather

Check the forecast on the morning of your trip and again at the launch. Check wind above 15 mph with particular care: at that strength a touring kayak is hard to hold on course, and a headwind on the way home can double your paddling time. If the wind is rising, shorten the route or stay ashore.

## On the water

Stay close to the shore when the water is cold, because cold water takes your strength in minutes. Keep clear of motor boats and cross their channels quickly and at a right angle. Paddle with a partner when you can.

## What to carry

Carry a whistle attached to your life jacket, a spare layer in a dry bag, water, sun protection and a phone in a waterproof case. A paddle leash stops your paddle drifting away after a capsize.

## If you capsize

Stay with your kayak: it floats, and it is easier to see than a swimmer. Hold on to your paddle, turn the boat upright and swim it to the nearest shore if you are close. Practice getting back into the boat in warm, shallow water before you need to do it for real.
"""),
    ("D08", "Boot Fitting Guide", "guide", "boot-fitting-guide.md", "2026-04-06", """
# Boot Fitting Guide

A boot that fits disappears on the trail. A boot that does not fit is all you think about. Fit matters more than brand, price or any feature, and you can check it at home.

## When to try boots on

Fit boots in the afternoon. Feet swell during the day, and they swell on a long hike in the same way, so a boot that fits in the morning can pinch by the evening. Wear the socks you plan to hike in.

## Length

With the boot unlaced, slide your foot forward until your toes touch the front. You should have a thumb's width at the toe when you then stand with your heel back in place. That space stops your toes hitting the front of the boot on a long descent.

## Heel and width

Lace the boot firmly and walk up a slope or a staircase. Your heel should stay down, with only a small lift. The widest part of your foot should sit in the widest part of the boot without pressure on the sides. Numb toes mean the boot is too narrow.

## Breaking boots in

Break in new boots over 20 miles before a long hike. Start with short walks on easy ground, then add distance and a loaded pack. Leather softens and shapes itself to your foot during those miles, and you find any sore spots while you are still close to home.

## Socks and insoles

Wear wool or synthetic hiking socks, never cotton, which holds moisture and causes blisters. If the boot fits in length but your arch aches, try a supportive insole before you change size.
"""),
    ("D09", "Returns and Refunds Policy (2025)", "policy", "returns-and-refunds-2025.md", "2025-01-06", """
# Returns and Refunds Policy

This policy explains how to send an item back to Lakeshore Outfitters and how you get your money back.

## Return window

You can return most items within 14 days of delivery. The item must be unused and still have its tags attached.

## Refunds

We send your refund to the original payment method within 10 business days of receiving the item.

## Used tents and kayaks

Tents and kayaks that have been used outdoors cannot be returned.
"""),
]

# D09 was replaced by D01 on this date. Only this table says so: the text of D09 does not.
SUPERSEDED = {"D09": "2026-01-05"}


def document_rows():
    """One row per document. `superseded_on` is empty for a document that is still valid."""
    return [{"doc_id": doc_id, "title": title, "doc_type": doc_type, "file_name": file_name,
             "content": markdown.strip() + "\n", "updated_date": updated,
             "superseded_on": SUPERSEDED.get(doc_id)}
            for doc_id, title, doc_type, file_name, updated, markdown in DOCUMENTS]


def chunk_rows():
    """Cut every document at its `##` headings. The title goes in front of every chunk."""
    rows = []
    for doc in document_rows():
        intro, *sections = doc["content"].split("\n## ")
        parts = [("Introduction", intro.split("\n", 1)[1].strip())]
        parts += [tuple(part.strip() for part in s.split("\n", 1)) for s in sections]
        for n, (heading, body) in enumerate(parts):
            rows.append({"chunk_id": f"{doc['doc_id']}-{n:02d}", "doc_id": doc["doc_id"],
                         "title": doc["title"], "heading": heading,
                         "chunk_text": f"{doc['title']} > {heading}\n{body}",
                         "updated_date": doc["updated_date"]})
    return rows


# A PDF is a list of numbered objects, a table saying
# at which byte each one starts, and a trailer. Text only, two standard fonts: that is
# small enough to write with string formatting, so nothing has to be installed.

PDF_LINES_PER_PAGE = 40


def _pdf_lines(markdown):
    """Markdown -> a list of (style, text) lines, body text wrapped to the page width."""
    lines = []
    for raw in markdown.strip().splitlines():
        if raw.startswith("## "):
            lines += [("gap", ""), ("heading", raw[3:])]
        elif raw.startswith("# "):
            lines.append(("title", raw[2:]))
        elif raw.strip():
            lines += [("body", part) for part in textwrap.wrap(raw, width=88)]
        else:
            lines.append(("gap", ""))
    return lines


def _page_stream(lines):
    """One page of text as PDF drawing commands: pick a font, show a line, move down."""
    fonts = {"title": "/F2 18 Tf", "heading": "/F2 13 Tf"}
    parts = ["BT", "72 730 Td", "16 TL"]
    for style, text in lines:
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        parts.append(f"{fonts.get(style, '/F1 11 Tf')} ({safe}) Tj T*")
    parts.append("ET")
    return "\n".join(parts)


def build_pdf(markdown):
    """A small, valid, text-only PDF of one markdown document, as bytes."""
    lines = _pdf_lines(markdown)
    pages = [lines[i:i + PDF_LINES_PER_PAGE] for i in range(0, len(lines), PDF_LINES_PER_PAGE)]
    font = "<< /Type /Font /Subtype /Type1 /BaseFont /{} /Encoding /WinAnsiEncoding >>"
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None,
               font.format("Helvetica"), font.format("Helvetica-Bold")]
    kids = []
    for page in pages:
        stream = _page_stream(page)
        kids.append(len(objects) + 1)
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                       "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                       f"/Contents {len(objects) + 2} 0 R >>")
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    refs = " ".join(f"{k} 0 R" for k in kids)
    objects[1] = f"<< /Type /Pages /Kids [{refs}] /Count {len(kids)} >>"
    return _assemble_pdf(objects)


def _assemble_pdf(objects):
    """Number the objects, record where each starts, and append the lookup table."""
    out, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    table_start = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    out += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{table_start}\n%%EOF\n"
    # cp1252 is one byte per character, so the offsets counted above are byte offsets too.
    return out.encode("cp1252", errors="replace")


SIZED_CATEGORIES = {"Footwear", "Apparel"}          # only these products can "not fit"

# The last opener of every list is ambiguous on purpose: it leans toward another category.
TICKET_TEXT = {
    "damaged_item": {
        "subjects": ["{product} arrived damaged", "Damaged on arrival", "Broken {product}",
                     "Problem with my delivery", "Item damaged in shipping"],
        "openers": [
            "The {product} arrived with a crack along one side.",
            "My {product} showed up with a torn seam right out of the box.",
            "One of the fastenings on the {product} was already snapped when I opened the package.",
            "The box was crushed in transit and the {product} inside is bent.",
            "I unpacked the {product} today and a part came off in my hand.",
            "The {product} came out of its bag with a hole I could put a finger through.",
            "There is a deep scratch across the {product} and a dent near the edge.",
            "The stitching on the {product} is coming apart and I have not even used it yet.",
            "The {product} I received looks like it was dropped: one corner is broken off.",
            "The {product} was broken on arrival and I would like my money back.",
        ],
        "details": [
            "The outer carton was soaked through when the courier handed it over.",
            "I took photos of the damage before touching anything else.",
            "Nothing else in the order was affected.",
            "It was meant for a trip next weekend, so the timing is bad.",
            "The packaging itself looked fine, which makes me think it left the warehouse like this.",
            "I kept all the original packaging in case you need it back.",
        ],
        "asks": [
            "Can you send a replacement as soon as possible?",
            "Please tell me how to get this replaced.",
            "I would like a replacement, or whatever is fastest.",
            "What do you need from me to sort this out?",
            "Can someone confirm that a replacement is on its way?",
        ],
    },
    "wrong_item": {
        "subjects": ["Wrong item received", "Not what I ordered", "Wrong product in the box",
                     "Order mix-up", "Received the wrong {product}"],
        "openers": [
            "I ordered the {product} and a completely different product was in the box.",
            "The packing slip says {product}, but that is not what you sent me.",
            "You shipped me someone else's order instead of my {product}.",
            "I received two of another item and no {product} at all.",
            "The {product} in my order was swapped for a different model.",
            "What arrived is not the {product} I paid for.",
            "My parcel had the right label and the wrong contents: no {product} inside.",
            "I opened the box expecting the {product} and found something I never ordered.",
            "I ordered the {product} in blue and received it in green.",
            "I ordered the {product} and received a smaller model than the one on my invoice.",
        ],
        "details": [
            "The item I got is still sealed and I have not used it.",
            "I double-checked my confirmation email and the order is correct on your side.",
            "The barcode on the bag does not match the one on the packing slip.",
            "This was a gift, so I need the right one soon.",
            "I am happy to send back what I received.",
            "Everything else in the order was correct.",
        ],
        "asks": [
            "Please send the correct item and tell me how to return this one.",
            "How do I exchange it for what I actually ordered?",
            "Can you ship the right product this week?",
            "Let me know whether I should send the wrong item back first.",
            "Please fix the order and confirm by email.",
        ],
    },
    "sizing": {
        "subjects": ["{product} sizing", "Size exchange", "Does not fit", "Wrong size for me",
                     "Fit question on {product}"],
        "openers": [
            "The {product} runs much smaller than the size chart says.",
            "I bought my usual size in the {product} and it is far too tight.",
            "The {product} is at least one size too big on me.",
            "I am between sizes and the {product} I picked is too loose.",
            "The {product} fits in length but is too narrow.",
            "My usual size in the {product} feels a full size small.",
            "The {product} is noticeably too large for the size on the label.",
            "The size on the {product} label matches my order, but the fit is nowhere near what I expected.",
            "I need to swap the {product} for one size up.",
            "The {product} does not fit, so I would like to send it back.",
        ],
        "details": [
            "I measured myself against your size chart before ordering.",
            "I have only tried it on indoors, and the tags are still attached.",
            "Other items I own in this size fit fine.",
            "A friend has the same one a size up and that fits me well.",
            "I would rather exchange it than return it.",
            "I need it for a trip at the end of the month.",
        ],
        "asks": [
            "Can I exchange it for the next size up?",
            "Which size do you recommend for me?",
            "How do I swap it for a different size?",
            "Is the next size down in stock?",
            "Please tell me how the exchange works.",
        ],
    },
    "shipping_delay": {
        "subjects": ["Where is my order?", "Late delivery", "Tracking not updating",
                     "Order has not arrived", "Delivery delay on {product}"],
        "openers": [
            "My order with the {product} was due last week and still has not arrived.",
            "Tracking for my {product} has not moved in six days.",
            "The courier marked my {product} as delivered, but nothing came to my address.",
            "I am still waiting for the {product} I ordered two weeks ago.",
            "The delivery estimate for my {product} has changed three times.",
            "My {product} has been stuck at the same sorting facility since Monday.",
            "I paid for expedited shipping on the {product} and it is now four days late.",
            "No tracking number was ever sent for my {product} order.",
            "The {product} was supposed to arrive before my trip and it is still in transit.",
            "Half of my order arrived on time, but the {product} is missing from the box.",
        ],
        "details": [
            "The tracking page just says 'in transit' with no date.",
            "I checked with my neighbors and with the building office.",
            "I leave for a trip on Friday.",
            "The confirmation email promised delivery within five business days.",
            "I have been home every day this week.",
            "Your chat told me to wait two more days, and those have passed.",
        ],
        "asks": [
            "Where is my parcel?",
            "Can you find out what is going on?",
            "Please give me a real delivery date.",
            "Can you resend it or chase the carrier?",
            "I need to know whether it will arrive this week.",
        ],
    },
    "refund_status": {
        "subjects": ["Refund not received", "Where is my refund?", "Refund status",
                     "Refund amount question", "Still waiting for my refund"],
        "openers": [
            "I sent back the {product} and have not received my refund.",
            "You confirmed my refund for the {product} and nothing has reached my account.",
            "It has been ten days since I returned the {product} and I am still waiting for the money.",
            "The return of my {product} shows as received, but the refund has not shown up.",
            "I was told the refund for the {product} would take a few days, and it has been more than a week.",
            "My bank has no record of the refund you promised for the {product}.",
            "I only got part of my money back for the {product}.",
            "The refund for my {product} went through, but the amount is lower than what I paid.",
            "I returned the {product} last month and the refund is still pending on my side.",
            "The {product} was damaged, I returned it, and I am still waiting to be paid back.",
        ],
        "details": [
            "The tracking for my return shows it reached your warehouse.",
            "I paid with the same card I am checking now.",
            "I have the return confirmation email if you need it.",
            "Nobody has told me why it is taking this long.",
            "I would like to know the exact amount you are sending back.",
            "This is the second time I am writing about it.",
        ],
        "asks": [
            "When will the refund arrive?",
            "Can you check the status of my refund?",
            "Please confirm the amount and the date.",
            "Can someone look into this today?",
            "Tell me what is holding it up.",
        ],
    },
    "product_question": {
        "subjects": ["Question about the {product}", "Product question",
                     "Before I use my {product}", "Need some advice", "{product} details"],
        "openers": [
            "Is the {product} suitable for winter conditions?",
            "How much does the {product} weigh?",
            "Can you tell me what the {product} is made of?",
            "Does the {product} come with a repair kit or spare parts?",
            "Is the {product} waterproof or only water resistant?",
            "What is the best way to clean and store the {product}?",
            "Will the {product} work for a week-long trip, or is it meant for day use?",
            "Does the {product} pack down small enough for carry-on luggage?",
            "Is there a newer version of the {product} coming soon?",
            "How long is the warranty on the {product}, and can I return it if it does not suit me?",
        ],
        "details": [
            "I just ordered one and want to be sure before I take it out.",
            "The product page does not say.",
            "I am comparing it with a similar one I already own.",
            "I am new to this and would rather ask than guess.",
            "I want to use it on a trip in the mountains next month.",
            "I could not find the answer in the manual.",
        ],
        "asks": [
            "Could you let me know?",
            "Any guidance would help.",
            "Can someone from your team advise?",
            "What would you recommend?",
            "Please point me to the right information.",
        ],
    },
}


REVIEW_OPENERS = {
    5: ["The {product} is the best piece of gear I bought this year.",
        "Could not be happier with the {product}.",
        "The {product} did everything I asked of it and more.",
        "Five stars for the {product}, no hesitation.",
        "The {product} is better than I expected at this price.",
        "I have recommended the {product} to everyone I go out with.",
        "The {product} feels built to last.",
        "Exactly what I wanted from the {product}."],
    4: ["The {product} is very good, with one small flaw.",
        "Solid choice: the {product} does its job well.",
        "I like the {product} a lot, though it is not perfect.",
        "The {product} performs well for the money.",
        "Good quality on the {product}, and it arrived quickly.",
        "The {product} is a reliable pick.",
        "Happy with the {product} overall.",
        "The {product} is well made and easy to use."],
    3: ["The {product} is fine, nothing special.",
        "Mixed feelings about the {product}.",
        "The {product} works, but I expected more.",
        "Average: the {product} is neither great nor bad.",
        "The {product} does the basics and not much else.",
        "The {product} is acceptable for occasional use.",
        "Some good and some bad with the {product}.",
        "The {product} is okay for the price."],
    2: ["The {product} disappointed me.",
        "I wanted to like the {product}, but it let me down.",
        "The {product} is not worth the price.",
        "Not impressed with the {product}.",
        "The {product} had problems from the first use.",
        "The {product} feels cheaper than it looks online.",
        "I would not buy the {product} again.",
        "The {product} fell short on my first trip."],
    1: ["The {product} failed on its first outing.",
        "Avoid the {product}.",
        "The {product} was a waste of money.",
        "Terrible experience with the {product}.",
        "The {product} broke almost immediately.",
        "I regret buying the {product}.",
        "The {product} is the worst gear purchase I have made.",
        "Nothing about the {product} worked as described."],
}

# What a happy and an unhappy customer says, by product category.
REVIEW_REMARKS = {
    "Camping":  (["It kept me warm and dry through a wet night.",
                  "Setting it up took a few minutes, even in the dark.",
                  "It packs down smaller than I expected."],
                 ["Condensation built up badly overnight.",
                  "A part bent the second time I set it up.",
                  "It is heavier than the listing suggests."]),
    "Hiking":   (["It felt comfortable on a long day out.",
                  "The adjustments are quick and they stay put.",
                  "It survived rocky trails without a mark."],
                 ["Something worked loose on the first steep descent.",
                  "It showed wear after one weekend.",
                  "It never felt comfortable, however I adjusted it."]),
    "Footwear": (["No blisters, even on the first long walk.",
                  "Grip on wet rock is excellent.",
                  "They were comfortable straight out of the box."],
                 ["The sole started to peel at the toe.",
                  "My heels were blistered within an hour.",
                  "They soaked through in light rain."]),
    "Apparel":  (["It is warm without feeling bulky.",
                  "It breathes well on steep climbs.",
                  "The fit is true to size."],
                 ["It pilled after two washes.",
                  "It runs small and the sleeves are short.",
                  "It does not keep the wind out."]),
    "Gear":     (["It is light enough that I forget I am carrying it.",
                  "It has worked every time I needed it.",
                  "Simple, tough and easy to pack."],
                 ["It felt flimsy from day one.",
                  "A piece snapped off in my pack.",
                  "It did not hold up to normal use."]),
    "Water":    (["It handled choppy water without trouble.",
                  "It is light and easy to carry to the launch.",
                  "It still looks new after a season on the lake."],
                 ["It did not survive a single season on the water.",
                  "It is awkward to carry and harder to store.",
                  "The finish scratched on the first launch."]),
}

REVIEW_CLOSERS = {"happy": ["Would buy again.", "Worth every dollar.", "Highly recommended."],
                  "mixed": ["Fine if you find it on sale.", "Decent, with caveats."],
                  "unhappy": ["I sent it back.", "Look elsewhere.", "I asked for a refund."]}
