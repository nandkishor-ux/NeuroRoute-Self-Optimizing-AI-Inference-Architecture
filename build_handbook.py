"""Writes a small SYNTHETIC company handbook (fictional company 'Orbit Technologies')
into data/docs/. This is the knowledge base for the RAG component."""
import os

DOCS = {
"leave_policy": """# Leave Policy
## Leave application procedure
Employees submit a leave application in the HR portal at least 3 working days before the leave starts. The reporting manager approves or rejects it within 2 working days. Emergency leave can be applied on the same day by email to the manager, and must be regularised in the portal within 2 days of return.
## Leave approval limit
A reporting manager can approve up to 5 consecutive days of leave. Leave of 6 to 15 days needs approval from the department head. Leave longer than 15 days needs HR Director approval.
## Leave entitlement
Every confirmed employee gets 24 paid leave days per year: 12 casual leaves, 8 earned leaves and 4 sick leaves. Unused earned leave up to 30 days carries forward to the next year. Casual and sick leave do not carry forward.
## Paternity and maternity leave
Paternity leave is 15 calendar days and must be taken within 6 months of the child's birth. Maternity leave is 26 weeks for the first two children. Adoption leave follows the same duration as paternity or maternity leave.
## Required documents for leave
Sick leave of more than 2 consecutive days needs a medical certificate from a registered doctor. Maternity and paternity leave need the hospital discharge summary or birth certificate. Leave for marriage needs the wedding invitation card.
## Leave notice period
Planned leave of 5 or more days needs 14 days of advance notice. Leave during the March financial year-end closing needs department head approval.
## Leave eligibility
Employees on probation get 1 casual leave per month, and no earned leave until confirmation. Interns are not eligible for paid leave.
""",
"travel_policy": """# Travel Policy
## Travel approval
Every business trip needs written approval from the reporting manager before booking. International travel also needs approval from the department head and the Finance Controller. Travel requests must be submitted at least 7 days before departure.
## Travel notice period
Domestic trips need 7 days of advance notice and international trips need 21 days. Last-minute travel is allowed only for client emergencies and needs department head approval.
## Maximum claim amount for travel
Hotel stays are reimbursed up to 6,000 rupees per night in metro cities and 4,000 rupees in other cities. Daily food allowance is 1,500 rupees for domestic travel and 50 US dollars for international travel. Flights must be economy class for journeys under 6 hours.
## Reimbursing travel expenses
Employees submit the expense report in the Finance portal with original bills attached within 10 working days of returning from the trip. The reporting manager approves the report, then Finance processes the payment.
## Travel claim review timeline
Finance reviews a travel claim within 7 working days of manager approval. Approved claims are paid in the next payroll cycle. Rejected claims can be appealed within 5 working days.
## Travel vendor and exceptions
Flights and hotels must be booked through the approved travel vendor. A change of travel vendor needs approval from the Procurement Head. Any exception to the travel rules needs approval from the Finance Controller.
""",
"it_security_policy": """# IT Security Policy
## Reporting a security incident
Any suspected security incident, such as a phishing email, lost laptop or unauthorised access, must be reported to the IT Security team at security@orbit.example within 2 hours of discovery. Employees must not try to investigate or delete evidence themselves.
## Incident reporting deadline
The IT Security team sends the first response within 4 hours. A written incident report is due within 3 working days of the incident being closed.
## Access cards
Employee access cards are valid for 12 months. Renewal must be requested at least 10 working days before the expiry date through the Admin desk. A lost access card must be reported to Admin immediately and is replaced for a fee of 500 rupees.
## IT support tickets
Employees file an IT support ticket in the service desk portal with the category, a short description and a screenshot if possible. Critical tickets are answered in 1 hour, normal tickets within 1 working day.
## Laptop replacement
Laptops are replaced every 4 years. A faulty laptop can be replaced earlier after the IT team confirms the fault. The request is raised through the service desk and approved by the department head. The old laptop must be returned within 3 working days of receiving the new one.
## Password and device rules
Passwords must be at least 12 characters and changed every 90 days. Multi-factor authentication is mandatory on all company accounts. Personal USB drives are not allowed on company laptops.
""",
"employee_handbook": """# Employee Handbook
## Working hours and remote work
Standard working hours are 9:30 to 18:30, Monday to Friday. Employees can work from home up to 2 days per week with prior approval from the reporting manager. Requests for remote work are raised in the HR portal at least 1 day in advance. Full-time remote work needs department head and HR approval.
## Probation
The probation period is 6 months. Performance is reviewed at 3 months and at the end of probation. Notice period during probation is 15 days.
## Comp-off
Employees who work on a weekend or a public holiday with manager approval get a compensatory day off. Comp-off must be claimed within 30 days of the extra working day, and it cannot be encashed.
## Overtime pay
Overtime is paid only to employees in grades L1 to L3, at 1.5 times the normal hourly rate, and needs prior written approval from the manager. Employees in grade L4 and above are not eligible for overtime pay.
## Dress code
The dress code is smart casual from Monday to Thursday. Casual wear is allowed on Fridays. Client-facing meetings require formal wear.
## Expense submission deadline
Expense claims must be submitted within 15 days of the expense date. Claims submitted after 30 days are rejected, except with Finance Controller approval.
## Annual review
The annual performance review cycle runs from April to March. Self-assessment is due by 15 April, and manager reviews are due by 30 April. Increments are effective from 1 June.
## Payroll bank details
To update bank details, the employee submits a request in the HR portal with a cancelled cheque or a bank statement. Changes made before the 15th of the month apply to that month's salary, and later changes apply from the next month.
## Meeting rooms
Meeting rooms are booked in the calendar system. A booking can be made up to 30 days ahead, and is released if nobody checks in within 15 minutes. Rooms for client meetings can be pre-blocked by the Admin desk.
## Eligibility for benefits
Health insurance covers the employee, spouse and up to two children from the date of joining. Employees are eligible for the learning allowance of 25,000 rupees per year after confirmation. Maximum claim for medical reimbursement is 15,000 rupees per year.
""",
"code_of_conduct": """# Code of Conduct
## Gifts from clients
Employees must not accept gifts worth more than 2,000 rupees from clients or vendors. Any gift must be declared to the manager and recorded in the gift register within 3 working days. Cash and cash equivalents are never allowed.
## Data sharing
Confidential company or client data must not be shared outside the company without written approval from the Data Protection Officer. Sharing data on personal email or messaging apps is prohibited.
## Filing a complaint
Employees can file a complaint about misconduct or harassment with the Ethics Committee at ethics@orbit.example. A complaint must be filed within 90 days of the incident. The identity of the complainant is kept confidential.
## Conflict of interest
Employees must declare any financial interest in a vendor, client or competitor to HR. Working for another company during employment needs written approval from the department head.
## Approvals and authority
Budget increases above 5 percent need approval from the Finance Controller. Client refunds above 50,000 rupees need approval from the Business Head. Software purchases above 100,000 rupees need approval from the CTO.
## Eligibility for ethics training
All employees must complete the ethics training within 30 days of joining and then every year. Employees who miss the annual training cannot be considered for promotion in that cycle.
""",
"refund_policy": """# Customer Refund Policy
## Returning a defective product
A customer can return a defective product within 30 days of delivery. The customer support team raises a return request, the courier picks up the product, and the refund or replacement is processed after the quality team inspects it.
## Refund review timeline
The quality team reviews a returned product within 5 working days. Approved refunds are credited to the original payment method within 7 working days of approval.
## Escalating a customer complaint
If a complaint is not resolved in 3 working days, the support agent escalates it to the Support Team Lead. If it is still open after 7 working days, the Customer Experience Manager takes it over and replies to the customer within 2 working days.
## Refund approval limits
Support agents can approve refunds up to 5,000 rupees. Refunds from 5,001 to 50,000 rupees need Support Team Lead approval. Refunds above 50,000 rupees need Business Head approval.
## Non-refundable items
Customised products, digital licences and items returned after 30 days are not refundable. Shipping charges are refunded only for defective products.
""",
"procurement_guideline": """# Procurement Guideline
## Raising a purchase order
Employees raise a purchase request in the procurement portal with the item description, quantity, estimated cost and justification. Purchases above 25,000 rupees need three vendor quotations. After approval, the Procurement team issues the purchase order to the vendor.
## Onboarding a new vendor
A new vendor must submit the registration form, GST certificate, PAN card, cancelled cheque and a signed non-disclosure agreement. Procurement and Finance verify the documents within 10 working days. Vendors are added to the approved list only after both teams sign off.
## Purchase approvals
Purchases up to 25,000 rupees are approved by the department head. Purchases from 25,001 to 100,000 rupees need Finance Controller approval. Purchases above 100,000 rupees need CTO approval for software and Business Head approval for everything else.
## Approval for a new hire
A new hire needs an approved headcount from the department head, the HR Director and the Finance Controller before the position is opened.
## Exceptions to the rules
Any exception to the procurement rules needs written approval from the Procurement Head and the Finance Controller. Exceptions are logged and reviewed every quarter.
""",
}

os.makedirs("data/docs", exist_ok=True)
for name, text in DOCS.items():
    with open(f"data/docs/{name}.md", "w", encoding="utf-8") as f:
        f.write(text.strip() + "\n")
print(f"Wrote {len(DOCS)} handbook documents to data/docs/")