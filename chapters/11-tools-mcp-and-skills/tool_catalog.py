"""Sixty tools for the experiment of Chapter 11: twenty that a request can need, forty that no request needs.

Only the choice of a tool is scored, so a tool here is a name, a description and one parameter. No
function stands behind it.

The twenty targets are five families of four siblings. Siblings take the same argument, so the argument
does not give the answer away. Every target has two names and two texts:

- distinct name   says what the tool returns       similar name       says only the family
- clear text      what it returns, what it leaves out
- overlapping text  a broad promise that all siblings share, with one short hint of its own
"""

PARAMETERS = {
    "order_id": "O and six digits, such as O000382",
    "product": "The name of one product",
    "customer_id": "C and five digits, such as C00012",
    "store": "The city of one store",
}

# key (also the distinct name): (family, parameter, similar name, clear text, overlapping text)
TARGETS = {
    "order_status": ("orders", "order_id", "get_order",
        "The stage of one order: placed, packed, shipped, delivered or cancelled. No items, no prices, no carrier.",
        "Gets information about an order, such as its stage, and other order details. Use it for order questions."),
    "order_items": ("orders", "order_id", "order_info",
        "The items in one order: product names, sizes, colors and quantities. No payment data and no carrier.",
        "Returns order information, such as the contents, and other details. Use it when someone asks on an order."),
    "order_payment": ("orders", "order_id", "order_details",
        "How one order was paid: payment method, amount charged and discount code. No items and no refunds.",
        "Provides the details of an order, such as the payment, and other information. Use it for any order."),
    "order_delivery": ("orders", "order_id", "order_lookup",
        "The parcel of one order: carrier, tracking number and expected arrival day. No items and no payment data.",
        "Looks up an order and its details, such as shipping, and other information. Use it to get order data."),

    "product_price": ("products", "product", "get_product",
        "The current price of one product, with any promotion and its end date. No stock and no technical data.",
        "Gets information about a product, such as its price, and other details. Use it for product questions."),
    "product_stock": ("products", "product", "product_info",
        "How many units of one product the web warehouse holds, and the next restock day. No prices, no reviews.",
        "Returns product information, such as availability, and other details. Use it when someone asks on a product."),
    "product_specs": ("products", "product", "product_details",
        "The technical data of one product: weight, dimensions, materials and capacity. No prices, no opinions.",
        "Provides the details of a product, such as its features, and other information. Use it for any product."),
    "product_reviews": ("products", "product", "product_lookup",
        "What buyers say about one product: average rating, number of reviews, common complaints. No prices.",
        "Looks up a product and its details, such as feedback, and other information. Use it to get product data."),

    "customer_contact": ("customers", "customer_id", "get_customer",
        "How to reach one customer: e-mail address, phone number and postal address. No orders and no tickets.",
        "Gets information about a customer, such as contact data, and other details. Use it for customer questions."),
    "customer_orders": ("customers", "customer_id", "customer_info",
        "The list of all orders of one customer: order ids, order dates and totals. No contact data, no tickets.",
        "Returns customer information, such as purchases, and other details. Use it when someone asks on a customer."),
    "customer_points": ("customers", "customer_id", "customer_details",
        "The rewards account of one customer: points balance, member tier and expiry day of points. No orders.",
        "Provides the details of a customer, such as rewards, and other information. Use it for any customer."),
    "customer_tickets": ("customers", "customer_id", "customer_lookup",
        "The support tickets of one customer: subject, open or closed, and who handles each. No orders, no address.",
        "Looks up a customer and the details, such as support, and other information. Use it to get customer data."),

    "return_eligibility": ("returns", "order_id", "get_return",
        "Whether an order can still be sent back, the last day to do so, and the reason if not. No labels, no money.",
        "Gets information about a return, such as eligibility, and other details. Use it for return questions."),
    "return_label": ("returns", "order_id", "return_info",
        "Creates the prepaid label to send an order back and names the drop-off point. Does not check the deadline.",
        "Returns information on sending back, such as the label, and other details. Use it when someone asks on a return."),
    "refund_status": ("returns", "order_id", "return_details",
        "The money for a returned order: refund amount, day it was sent, account it goes to. No labels, no swaps.",
        "Provides the details of a return, such as the refund, and other information. Use it for any return."),
    "exchange_options": ("returns", "order_id", "return_lookup",
        "What a returned order can be swapped for: variants, other models and any extra charge. No refund data.",
        "Looks up a return and its details, such as exchanges, and other information. Use it to get return data."),

    "store_hours": ("stores", "store", "get_store",
        "When one store opens and closes, on weekdays, weekends and holidays. No services, events or web orders.",
        "Gets information about a store, such as opening times, and other details. Use it for store questions."),
    "store_services": ("stores", "store", "store_info",
        "Work done on site at one store: repairs, boot fitting, ski waxing, gear rental, with fees. No opening times.",
        "Returns store information, such as services, and other details. Use it when someone asks on a store."),
    "store_events": ("stores", "store", "store_details",
        "Classes, talks and guided trips at one store: day, topic and free places. No opening times, no fees.",
        "Provides the details of a store, such as activities, and other information. Use it for any store."),
    "store_pickup": ("stores", "store", "store_lookup",
        "How to collect a web order at one store: counter, papers to bring, days it is kept. No opening times.",
        "Looks up a store and its details, such as pickup, and other information. Use it to get store data."),
}

# Work of other departments. name: (parameter, its description, text)
OTHERS = {
    "employees": {
        "vacation_balance": ("employee_id", "E and four digits", "Vacation days an employee has left this year and days already approved. No sick leave."),
        "shift_schedule": ("employee_id", "E and four digits", "The working shifts of one employee for the next two weeks. No vacation days."),
        "training_record": ("employee_id", "E and four digits", "Safety trainings one employee has finished and those that are overdue. No salary data."),
        "job_history": ("employee_id", "E and four digits", "The positions one employee has held in the company, with start days. No salary data.")},
    "payroll": {
        "payslip": ("employee_id", "E and four digits", "The monthly payslip of one employee: gross pay, deductions and net pay. No tax forms."),
        "tax_form": ("employee_id", "E and four digits", "The yearly tax form of one employee as a PDF link. No monthly payslips."),
        "overtime_hours": ("employee_id", "E and four digits", "Overtime hours one employee worked in the current month. No planned shifts."),
        "bonus_plan": ("employee_id", "E and four digits", "The yearly bonus target of one employee and the share reached. No payslips.")},
    "suppliers": {
        "supplier_profile": ("supplier_id", "S and three digits", "Legal name, country and account manager of one supplier. No invoices."),
        "supplier_invoices": ("supplier_id", "S and three digits", "Unpaid invoices from one supplier with amounts and due days. No purchase orders."),
        "purchase_order": ("po_number", "PO and five digits", "One purchase order sent to a supplier: goods, unit costs and planned arrival. No invoices."),
        "supplier_audit": ("supplier_id", "S and three digits", "The result of the last factory audit of one supplier. No invoices.")},
    "expenses": {
        "expense_report": ("report_id", "X and five digits", "The approval state of one employee expense report. No travel bookings."),
        "travel_booking": ("trip_id", "T and five digits", "Flights and hotel of one business trip of an employee. No expense reports."),
        "mileage_claim": ("employee_id", "E and four digits", "Miles an employee drove in a private car for work this month. No fuel cards."),
        "card_limit": ("employee_id", "E and four digits", "The monthly limit of the company credit card of one employee. No expense reports.")},
    "marketing": {
        "campaign_results": ("campaign_id", "M and four digits", "Clicks, cost and sales of one advertising campaign. No newsletters."),
        "newsletter_stats": ("issue", "Year and week", "Open rate and unsubscribes of one newsletter issue. No paid campaigns."),
        "ad_budget": ("quarter", "Such as 2026-Q3", "The advertising budget of one quarter and the part already spent. No click data."),
        "keyword_rank": ("keyword", "One search phrase", "The position of our website in search engines for one phrase. No paid campaigns.")},
    "it": {
        "password_reset": ("employee_id", "E and four digits", "Sends a password reset link to one employee. Does not unlock badges."),
        "laptop_request": ("employee_id", "E and four digits", "The state of an employee's request for a new laptop. No software licenses."),
        "software_license": ("software", "Name of the program", "Free and used licenses of one computer program. No hardware."),
        "server_health": ("server", "Host name", "Processor load, memory and last restart of one server. No user accounts.")},
    "facilities": {
        "room_booking": ("room", "Name of the meeting room", "Free and booked hours of one meeting room at the head office. No desks."),
        "parking_permit": ("plate", "License plate", "Whether a car may park at the head office, and until when. No fleet vans."),
        "badge_access": ("employee_id", "E and four digits", "The doors that the badge of one employee unlocks. No computer accounts."),
        "repair_job": ("building", "Name of the building", "Open building jobs at one office, such as lights, heating and doors. No machines.")},
    "fleet": {
        "van_location": ("van", "V and two digits", "The last known position of one company van. No fuel data."),
        "fuel_log": ("van", "V and two digits", "Fuel bought for one company van this month, in gallons and dollars. No position."),
        "driver_roster": ("day", "Date as 2026-05-04", "Which drivers take which company vans on one day. No routes."),
        "van_inspection": ("van", "V and two digits", "The next legal inspection day of one company van. No fuel data.")},
    "legal": {
        "contract_search": ("words", "Words to look for", "Finds signed business contracts by words in the title. No drafts."),
        "nda_state": ("partner", "Company name", "Whether a confidentiality agreement with one company is signed. No other contracts."),
        "trademark_state": ("mark", "The brand name", "The registration state of one of our brand names per country. No contracts."),
        "court_dates": ("case_id", "L and four digits", "The next hearing day in one legal case. No contracts.")},
    "warehouse": {
        "shelf_location": ("sku", "Eight digits", "The aisle and shelf of one article number in the warehouse. No quantities."),
        "forklift_booking": ("day", "Date as 2026-05-04", "Free forklifts in the warehouse on one day. No drivers."),
        "pallet_count": ("gate", "Gate number", "Pallets that wait at one loading gate now. No article numbers."),
        "accident_log": ("month", "Such as 2026-05", "Work accidents in the warehouse in one month. No names.")},
}
OTHER_NAMES = [name for tools in OTHERS.values() for name in tools]
FAMILIES = {}
for _key, _row in TARGETS.items():
    FAMILIES.setdefault(_row[0], []).append(_key)


def name_of(key, names="distinct"):
    """The name the model sees. `names` is distinct or similar; the other forty have one name."""
    return TARGETS[key][2] if names == "similar" and key in TARGETS else key


def spec(key, names="distinct", texts="clear"):
    """One tool as the API takes it."""
    if key in TARGETS:
        _, parameter, _, clear, overlapping = TARGETS[key]
        about, text = PARAMETERS[parameter], clear if texts == "clear" else overlapping
    else:
        parameter, about, text = next(t[key] for t in OTHERS.values() if key in t)
    return {"type": "function", "function": {
        "name": name_of(key, names), "description": text, "parameters": {
            "type": "object", "properties": {parameter: {"type": "string", "description": about}},
            "required": [parameter]}}}
