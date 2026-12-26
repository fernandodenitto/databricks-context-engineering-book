"""140 requests, seven per target tool, written by hand.

Each line holds the request, the argument it names, and the fact it asks for. The rule for the right tool:
the fact stands in the part of a clear description that says what the tool returns, and only one of the
sixty tools has it there. In the overlapping texts the right tool is the one whose hint covers the fact, and
no request uses the word of a sibling's hint: "Has it been shipped?" asks for the stage, but would fit a
sibling that promises "shipping" just as well. tests/test_ch11_tools.py checks both rules. The first request
of each tool belongs to the pilot, the other six to the full run.
"""

from tool_catalog import TARGETS

LINES = """
order_status | Has order O001358 been packed yet? | O001358 | packed
order_status | I asked you to cancel O002214. Is it really cancelled now? | O002214 | cancelled
order_status | Is O000871 still only placed, or are you already working on it? | O000871 | placed
order_status | Did my cancellation of O003102 go through? | O003102 | cancelled
order_status | Are you still packing O001977? | O001977 | packed
order_status | Has anybody packed O001246 yet? | O001246 | packed
order_status | Someone on the phone cancelled O002618 for me. Does the system say so too? | O002618 | cancelled
order_items | Which color of fleece did I pick in O001120? | O001120 | colors
order_items | How many headlamps are in O002045? | O002045 | quantities
order_items | What size are the boots in O000333? | O000333 | sizes
order_items | I forgot what I bought in O002780. Which products were they? | O002780 | product names
order_items | Did I put one dry bag in O001604, or two? | O001604 | quantities
order_items | Which size of rain shell is in O002207? | O002207 | sizes
order_items | Is there a camping stove in O000518? | O000518 | product names
order_payment | Which card did I use for O001245? | O001245 | payment method
order_payment | How much did you charge me for O002901? | O002901 | amount charged
order_payment | Was my discount code applied to O000742? | O000742 | discount code
order_payment | Did O001833 go through PayPal or a gift card? | O001833 | payment method
order_payment | What total did you take from my account for O002456? | O002456 | amount charged
order_payment | Which discount code did I use for O003008? | O003008 | discount code
order_payment | By which method did I pay for O001671? | O001671 | payment method
order_delivery | Which carrier has the parcel for O001509? | O001509 | carrier
order_delivery | I need the tracking number of O002333. | O002333 | tracking number
order_delivery | On which day should O000918 get here? | O000918 | expected arrival day
order_delivery | I want to follow O002675 on the website of the parcel service. What number do I type in? | O002675 | tracking number
order_delivery | Will O003050 be at my door before Friday? | O003050 | expected arrival day
order_delivery | Who brings me O002129, UPS or FedEx? | O002129 | carrier
order_delivery | What day will O000657 arrive? | O000657 | expected arrival day
product_price | How much is the Ridgeline 2P Tent? | Ridgeline 2P Tent | current price
product_price | Until when is the Alpenglow Fleece on promotion? | Alpenglow Fleece | promotion
product_price | What does the Lakeshore Touring Kayak cost today? | Lakeshore Touring Kayak | current price
product_price | Is there a promotion on the Glacier Sunglasses at the moment? | Glacier Sunglasses | promotion
product_price | I have 100 dollars. Is that enough for the Basecamp Camping Stove? | Basecamp Camping Stove | current price
product_price | Are the Cascade Hiking Boots on promotion this week? | Cascade Hiking Boots | promotion
product_price | What do I pay for one pair of Switchback Trekking Poles? | Switchback Trekking Poles | current price
product_stock | Do you have the Summit Insulated Jacket in the web warehouse? | Summit Insulated Jacket | units
product_stock | When will the Driftline Paddle be back in the web shop? | Driftline Paddle | next restock day
product_stock | We need 30 Lumen 400 Headlamps for a group. Are there that many to ship? | Lumen 400 Headlamp | units
product_stock | The site says the Otter Dry Bag 20L is sold out. When do you get more? | Otter Dry Bag 20L | next restock day
product_stock | How many Torrent 65L Backpacks are left online? | Torrent 65L Backpack | units
product_stock | Are any Ridgeline 4P Tents left in the web warehouse? | Ridgeline 4P Tent | units
product_stock | On what day do you restock the Merino Base Layer? | Merino Base Layer | next restock day
product_specs | How heavy is the Torrent 40L Backpack? | Torrent 40L Backpack | weight
product_specs | What is the Drizzle Rain Shell made of? | Drizzle Rain Shell | materials
product_specs | How long is the Ridgeline 4P Tent when it is folded? | Ridgeline 4P Tent | dimensions
product_specs | How much water fits in the Hydra 2L Water Bladder if I fill it to the top? | Hydra 2L Water Bladder | capacity
product_specs | Is there any wool in the Merino Base Layer besides merino? | Merino Base Layer | materials
product_specs | How much does the Ember Down Sleeping Bag weigh? | Ember Down Sleeping Bag | weight
product_specs | How wide is the Basecamp Camping Stove? | Basecamp Camping Stove | dimensions
product_reviews | Are other buyers happy with the Cascade Hiking Boots? | Cascade Hiking Boots | what buyers say
product_reviews | What do people complain about with the Riverbed Trail Runners? | Riverbed Trail Runners | common complaints
product_reviews | How many stars does the Ember Down Sleeping Bag have? | Ember Down Sleeping Bag | average rating
product_reviews | How many people have reviewed the Switchback Trekking Poles? | Switchback Trekking Poles | number of reviews
product_reviews | Did anyone report that the Trailside First Aid Kit falls apart? | Trailside First Aid Kit | common complaints
product_reviews | What rating do buyers give the Lumen 400 Headlamp? | Lumen 400 Headlamp | average rating
product_reviews | What is the most common complaint about the Drizzle Rain Shell? | Drizzle Rain Shell | common complaints
customer_contact | Which e-mail address do we have for customer C00231? | C00231 | e-mail address
customer_contact | I have to call customer C00417. What is the number? | C00417 | phone number
customer_contact | Where does customer C01102 live? | C01102 | postal address
customer_contact | Customer C00065 says our mails never arrive. Where do we send them? | C00065 | e-mail address
customer_contact | Give me the mobile number of customer C00890. | C00890 | phone number
customer_contact | To which street address do we write to customer C00528? | C00528 | postal address
customer_contact | What is the e-mail address of customer C00973? | C00973 | e-mail address
customer_orders | When did customer C00312 last order something? | C00312 | order dates
customer_orders | How much has customer C00748 spent with us in all orders together? | C00748 | totals
customer_orders | Customer C01015 lost the confirmation. Which order ids belong to them? | C01015 | order ids
customer_orders | How many times has customer C00129 ordered from us? | C00129 | order ids
customer_orders | Did customer C00556 buy anything in March? | C00556 | order dates
customer_orders | On which days did customer C00639 order? | C00639 | order dates
customer_orders | What was the total of the largest order of customer C01127? | C01127 | totals
customer_points | How many points does customer C00204 have? | C00204 | points balance
customer_points | When do the points of customer C00671 run out? | C00671 | expiry day of points
customer_points | Which member tier has customer C00933 reached? | C00933 | member tier
customer_points | Is customer C00018 a gold member? | C00018 | member tier
customer_points | Does customer C01144 have enough points for a 20 dollar reward? | C01144 | points balance
customer_points | Will customer C00385 lose points at the end of the year? | C00385 | expiry day of points
customer_points | What is the points balance of customer C00714? | C00714 | points balance
customer_tickets | Does customer C00377 have an open support ticket? | C00377 | open or closed
customer_tickets | Which colleague is handling the complaint of customer C00809? | C00809 | who handles
customer_tickets | What did customer C00452 write to support about? | C00452 | subject
customer_tickets | Has the support case of customer C01090 been closed? | C01090 | open or closed
customer_tickets | Who should I ask about the open case of customer C00266? | C00266 | who handles
customer_tickets | What is the ticket of customer C00196 about? | C00196 | subject
customer_tickets | Are all support tickets of customer C00842 closed? | C00842 | open or closed
return_eligibility | Can I still send back O001412? | O001412 | can still be sent back
return_eligibility | What is the last day to return O002087? | O002087 | the last day to do so
return_eligibility | Why does the site refuse my return of O000595? | O000595 | the reason if not
return_eligibility | Is it too late to return O002960? | O002960 | can still be sent back
return_eligibility | By when must I decide whether to keep O001731? | O001731 | the last day to do so
return_eligibility | Am I still allowed to return O001553? | O001553 | can still be sent back
return_eligibility | Until which day can I send back O000928? | O000928 | the last day to do so
return_label | Please make me a label to send O002108 back. | O002108 | prepaid label
return_label | Where do I drop off the return parcel for O001366? | O001366 | drop-off point
return_label | My return for O000814 is boxed up. I still need the sticker for the parcel. | O000814 | prepaid label
return_label | I lost the return label for O002531. Can I have a new one? | O002531 | prepaid label
return_label | O001950 is packed for its return. Which shop takes the parcel? | O001950 | drop-off point
return_label | Where can I hand in the return parcel for O002471? | O002471 | drop-off point
return_label | Send me the prepaid label for returning O003027, please. | O003027 | prepaid label
refund_status | I sent O001287 back. Has my money been sent? | O001287 | day it was sent
refund_status | How much will I get back for the return of O002742? | O002742 | refund amount
refund_status | Does the refund for O000466 go to my card or my gift card? | O000466 | account it goes to
refund_status | On what day did you pay the refund for O002019? | O002019 | day it was sent
refund_status | My refund for O001698 looks too small. What amount did you send? | O001698 | refund amount
refund_status | To which account did the refund for O001139 go? | O001139 | account it goes to
refund_status | How many dollars do I get back for returning O002853? | O002853 | refund amount
exchange_options | The boots in O001077 are too small. Which other variants can I swap them for? | O001077 | variants
exchange_options | Can I swap the tent from O002364 for a different model? | O002364 | other models
exchange_options | Would I have to pay extra to exchange O000689 for the bigger pack? | O000689 | extra charge
exchange_options | I want another color instead of the jacket in O001845. What can I choose from? | O001845 | variants
exchange_options | Which other models could I take in exchange for O002598? | O002598 | other models
exchange_options | Which sizes can I get instead if I exchange the jacket in O000774? | O000774 | variants
exchange_options | What would I pay on top to swap O002190 for a larger tent? | O002190 | extra charge
store_hours | When does the Denver store open on Sunday? | Denver | opens
store_hours | Until what time is the Boulder store open tonight? | Boulder | closes
store_hours | Is the Moab store closed on Thanksgiving? | Moab | holidays
store_hours | Can I come to the Seattle store at 8 in the morning? | Seattle | opens
store_hours | I finish work at 6. Is the Portland store still open then? | Portland | closes
store_hours | What time does the Denver store close on Saturday? | Denver | closes
store_hours | Is the Moab store open on New Year's Day? | Moab | holidays
store_services | Can the Denver store wax my skis? | Denver | ski waxing
store_services | Does the Boulder store rent out snowshoes? | Boulder | gear rental
store_services | What does the Moab store charge to fix a torn tent? | Moab | repairs
store_services | Can someone at the Seattle store fit my boots? | Seattle | boot fitting
store_services | I would like to borrow a kayak for a weekend from the Portland store, for a fee. Is that possible? | Portland | gear rental
store_services | Does the Seattle store repair broken zippers? | Seattle | repairs
store_services | How much does ski waxing cost at the Boulder store? | Boulder | ski waxing
store_events | Is there a map reading class at the Denver store this month? | Denver | classes
store_events | Are there free places on the next guided trip of the Boulder store? | Boulder | free places
store_events | Who can tell me what the next talk at the Moab store is about? | Moab | talks
store_events | On which day is the next climbing class at the Seattle store? | Seattle | classes
store_events | Does the Portland store take groups on guided hikes? | Portland | guided trips
store_events | What is the topic of the next evening talk at the Seattle store? | Seattle | talks
store_events | Is there room for two more in the knot class at the Portland store? | Portland | free places
store_pickup | What do I have to bring to collect my web order at the Denver store? | Denver | papers to bring
store_pickup | How many days does the Boulder store keep a web order for me? | Boulder | days it is kept
store_pickup | Which counter at the Moab store hands out web orders? | Moab | counter
store_pickup | Do I need my passport to collect a web order at the Seattle store? | Seattle | papers to bring
store_pickup | I can collect my web order in Portland only in ten days. Will the store still have it? | Portland | days it is kept
store_pickup | Where inside the Denver store do I collect my web order? | Denver | counter
store_pickup | How long will the Moab store hold my web order? | Moab | days it is kept
"""


def all_requests():
    """[{"question_id", "text", "key", "argument", "fact", "stage"}] in a fixed order."""
    found, count = [], {}
    for line in LINES.strip().splitlines():
        key, text, argument, fact = (part.strip() for part in line.split(" | "))
        count[key] = number = count.get(key, 0) + 1
        found.append({"question_id": f"{key}-{number}", "text": text, "key": key, "argument": argument,
                      "fact": fact, "family": TARGETS[key][0], "stage": "pilot" if number == 1 else "full"})
    return found


def for_stage(stage):
    """One request of every tool, then the next of every tool: a run that ends early keeps all tools."""
    found = [r for r in all_requests() if r["stage"] == stage]
    return sorted(found, key=lambda r: r["question_id"].rsplit("-", 1)[1])
