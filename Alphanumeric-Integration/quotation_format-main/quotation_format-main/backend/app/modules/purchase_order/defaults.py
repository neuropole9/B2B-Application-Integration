from __future__ import annotations


DEFAULT_COMPANY = {
    "legalName": "ALPHANUMERIC INNOVATIONS PRIVATE LIMITED",
    "displayName": "M/s. AlphaNumeric Innovations Pvt Ltd",
    "address": (
        "5th Floor, Plot No 319,320,\n"
        "SY NO 11/14-11/18,\n"
        "Shaikpet, Madhapur Malkajgiri,\n"
        "Hyderabad – 500081,\n"
        "Telangana, India."
    ),
    "gstin": "36ABGCA6370H1ZK",
    "cin": "U43211TS2026PTC222222",
    "footerName": "ALPHANUMERIC INNOVATIONS PRIVATE LIMITED",
    "footerAddress": (
        "East Avenue, Rd Number 48, SBH Officers Colony, Mega Hills, "
        "Madhapur, Hyderabad, Telangana 500081"
    ),
    "logoAssetId": None,
    "useDefaultLogo": True,
    "sealAssetId": None,
    "signatureAssetId": None,
    "includeSeal": False,
    "includeSignature": False,
}

DEFAULT_CLOSINGS = [
    (
        "We are pleased issue this Purchase Order Subjected to approval from ANIPL. "
        "The description and quantity of material to be Supplied, Price, Payment "
        "terms, delivery schedule and warranty and other terms and conditions are "
        "detailed in the Annexure enclosed to this Purchased Order. This Purchase "
        "Order is Issued to you in duplicate."
    ),
    (
        "We hereby request you to communicate your acceptance by signing on the "
        "duplicate copy of this Purchase Order with an endorsement 'accepted' and "
        "send the same to us within a period of 3 days from the date of this P.O."
    ),
    (
        "This P.O. will become binding and concluded contract between us only upon "
        "receipt of your acceptance in the above mode."
    ),
]

DEFAULT_TERMS = [
    {
        "id": "scope",
        "title": "SCOPE OF THE CONTRACT",
        "description": "The Contract relates to Supply of 11KV HT Outdoor 3 VCB Panel Boards.",
        "selected": True,
    },
    {
        "id": "price",
        "title": "PRICE",
        "description": (
            'The prices noted under "Schedule of Materials" are "Firm" in Rupees on '
            "Ex-works basis and Exclusive of all Taxes, Packing & Forwarding and other "
            "legally permissible duties and levies wherever applicable, handling "
            "charges to cover the transport by road from destination to site/stores. "
            "Freight & Insurance applicable."
        ),
        "selected": True,
    },
    {
        "id": "delivery",
        "title": "DELIVERY SCHEDULE",
        "description": (
            "The delivery period will be on or before 28th December 2026 from the "
            "date of receipt of approved drawing and along with approved technical "
            "data sheets from ANIPL."
        ),
        "selected": True,
    },
    {
        "id": "payment",
        "title": "TERMS OF PAYMENT",
        "description": (
            "50% Advance payment along with PO and Acceptance from your end. Balance "
            "with 100% taxes will be made against Proforma invoice before dispatch.\n\n"
            "Invoice of the contractor in triplicate along with advance stamped receipt.\n\n"
            "Proof of delivery i.e. Receipted Delivery Challan in original issued by "
            "Consignee duly signed in ink With the requisite office seal.\n\n"
            "Photocopy of ORIGINAL FOR BUYER copy of invoice-cum-delivery challan duly "
            "attested by owner of the company or his authorized representative.\n\n"
            "NOTE:\n\n"
            "1. Any item/equipment which are having shelf life shall be brought to "
            "site at the time of erection only. ANIPL is not responsible for any such "
            "material becoming un-usable due to delay in execution of the project.\n"
            "2. The Guaranteed Technical Particulars for the equipment/material being "
            "supplied shall be provided with the bid as specified in the Technical "
            "Specification. The Bids without the Guaranteed Technical Particulars "
            "shall be treated as non-responsive."
        ),
        "selected": True,
    },
    {
        "id": "currency",
        "title": "CURRENCY OF PAYMENT",
        "description": "All payments shall be made in non-convertible Indian Rupees.",
        "selected": True,
    },
    {
        "id": "loss-damage",
        "title": "RESPONSIBILITY OF THE SUPPLIER FOR LOSS OR DAMAGE",
        "description": (
            "The supplier is responsible for the safe delivery of the goods in good "
            "condition and in full shape without any shortages at the destination. He "
            "should acquaint of the conditions obtaining for handling and transport of "
            "the goods to destination and shall include and provide for security and "
            "protective packing of the goods to avoid damage in transit.\n\n"
            "External damages or shortages that are primarily the results of rough "
            "handling in transit or due to defective packing, will be intimated to you "
            "within 15 days of receipt of materials at stores. Internal defects, "
            "damages or shortages which cannot ordinarily be detected on superficial "
            "usual examination or those arising due to bad handling in transit or "
            "defective packing or other reasons, would be intimated to you within two "
            "months from the date of receipt of materials at stores/site. In either "
            "case the defective/damaged Materials should be replaced and the shortages "
            "made good by you free of cost to the ANIPL.\n\n"
            "If no steps are taken within 15 days of receipt of intimation of defects "
            "or such other reasonable time as the ANIPL may deem proper to afford, "
            "the ANIPL may without prejudice to its other rights and remedies cause "
            "to be repaired or rectified the defective material or replace the same "
            "and recover the expenditures incurred thereof from the deposits such as "
            "Bid Security, Performance Security or other monies available with the "
            "ANIPL or by resorting to legal action.\n\n"
            "For the purpose of any legal construction, the material shall be deemed "
            "to pass into ANIPL ownership only at the destination where they are "
            "delivered and accepted."
        ),
        "selected": True,
    },
    {
        "id": "delay-penalty",
        "title": "PENALTY FOR DELAY IN SUPPLIES",
        "description": (
            "The time for and the dates for delivery mentioned in the contract will "
            "be deemed to be the essence of the contract. Subject to Force Majeure "
            "Clause as given at clause 10, if the Supplier fails to deliver any or "
            "all of the Materials or to perform the Services within the period(s) "
            "specified in the Contract, the Purchaser will, without prejudice to its "
            "other remedies under the Contract, deduct from the Contract Price, as "
            "liquidated damages, a sum equivalent to 0.5% per week or part thereof on "
            "the undelivered portion subject to a maximum of 5% of the total value of "
            "the contract. Once the maximum is reached the Purchaser may consider "
            "termination of the contract.\n\n"
            "The check measurement date in Form-13 i.e., the date of receipt of "
            "materials at destination stores in good condition be taken as the date "
            "of delivery. Materials/Equipment which are not of acceptable quality or "
            "are not conforming to the specification would be deemed to be not "
            "delivered. For penalty, the number of days would be rounded off to the "
            "nearest week and penalty calculated accordingly.\n\n"
            "The penalty specified above will be levied and would be adjusted against "
            "subsequent pending bills if required."
        ),
        "selected": True,
    },
    {
        "id": "force-majeure",
        "title": "FORCE MAJEURE",
        "description": (
            "The Supplier will not be liable for forfeiture of its performance "
            "security, penalty for late delivery, or termination for default if and "
            "to the extent that its delay in performance or other failure to perform "
            "its obligations under the Contract is the result of an event of Force "
            "Majeure.\n\n"
            'For purposes of this clause, "Force Majeure" means an event beyond the '
            "control of the Supplier and not involving the Supplier's fault or "
            "negligence and not foreseen. Such events may include, but are not "
            "restricted to wars or revolutions, fires, floods, epidemics, quarantine "
            "restrictions, and freight embargoes.\n\n"
            "If a Force Majeure situation arises, the supplier promptly notifies the "
            "Purchaser in writing of such condition and the cause thereof. Unless "
            "otherwise directed by the Purchaser in writing, the Supplier will "
            "continue to perform its obligations under the Contract as far as is "
            "reasonably practicable and will seek all reasonable alternative means "
            "for performance not prevented by the Force Majeure event."
        ),
        "selected": True,
    },
    {
        "id": "warranty",
        "title": "WARRANTY",
        "description": (
            "18 Months from Supply or 12 months from date of commissioning, whichever "
            "period concludes earlier as per ANIPL specification."
        ),
        "selected": True,
    },
    {
        "id": "dispatch",
        "title": "DISPATCH INSTRUCTIONS",
        "description": (
            "The dispatch instructions will be communicated to you while approving "
            "the Test Certificate furnished, as and when the materials are inspected. "
            "You have to dispatch the material to site, as given in the Dispatch "
            "Instructions. The materials shall be dispatched by Road Transport through "
            "reliable transport agency. The particulars regarding destination consignee "
            "and paying authority will be furnished when the materials are ready for "
            "dispatch. Freight charges are under ANIPL scope.\n\n"
            "Materials, which are not of acceptable quantity or are not conforming to "
            "IS specified in Tender Documents, or are not as per approved drawings, "
            "would be deemed to be not delivered."
        ),
        "selected": True,
    },
    {
        "id": "general-conditions",
        "title": "GENERAL CONDITIONS OF CONTRACT",
        "description": (
            "Except in so far as it is provided otherwise in this contract, you shall "
            "abide by the terms and conditions appended to the specification. Except "
            "as specifically accepted in this order the terms and conditions mentioned "
            "in your quotation under reference are not accepted.\n\n"
            "The risk in the property rests with the supplier till the goods are "
            "received in good condition at the destination stores and accepted."
        ),
        "selected": True,
    },
    {
        "id": "risk",
        "title": "RISK",
        "description": (
            "The risk in the property rests with the supplier till the goods are "
            "received in good condition at the destination stores and accepted."
        ),
        "selected": True,
    },
    {
        "id": "tests",
        "title": "TESTS",
        "description": "All tests followed by as per ANIPL specifications.",
        "selected": True,
    },
    {
        "id": "material-workmanship",
        "title": "MATERIAL & WORKMANSHIP",
        "description": (
            "All the materials shall be of the best class and shall be capable of "
            "satisfactory operation in the tropics under service conditions without "
            "distortion or deterioration. No welding or filling or plugging of "
            "defective parts shall be permitted, unless otherwise specified they "
            "shall conform to the requirement of the appropriate Indian, British or "
            "American standards (where a standard specification covering the material "
            "in question has not been published the standards of the American society "
            "for testing of materials should be followed).\n\n"
            "The entire design and construction shall be capable of Withstanding the "
            "several stresses likely to occur in actual services and of resisting "
            "rough handling during transport."
        ),
        "selected": True,
    },
    {
        "id": "insurance",
        "title": "INSURANCE",
        "description": "Transit insurance is under ANIPL scope.",
        "selected": True,
    },
    {
        "id": "billing-address",
        "title": "BILLING ADDRESS",
        "description": "Details will be informed at dispatch time.",
        "selected": True,
    },
    {
        "id": "amendments",
        "title": "CONTRACT AMENDMENTS",
        "description": (
            "No variation in or modification of the terms of the contract be made "
            "except by written amendment by the Purchaser and accepted by the supplier."
        ),
        "selected": True,
    },
    {
        "id": "disputes",
        "title": "SETTLEMENT OF DISPUTES",
        "description": (
            "If any dispute or difference of any kind whatsoever will arise between "
            "the Purchaser and the Supplier in connection with or arising out of the "
            "Contract, the parties will make every effort to resolve amicably such "
            "dispute or difference by mutual consultation.\n\n"
            "If, after thirty (30) days the parties have failed to resolve their "
            "dispute or difference by such mutual consultation, then either the "
            "Purchaser or the Supplier may give notice to the other party of its "
            "Intention to commence arbitration, as to the matter in dispute, and no "
            "arbitration in respect of this matter may be commenced unless such "
            "notice is given.\n\n"
            "Notwithstanding any reference to arbitration herein,\n\n"
            "The parties continue to perform their respective obligations under the "
            "Contract unless they otherwise agree; and\n\n"
            "The Purchaser will pay the Supplier any monies due to the Supplier."
        ),
        "selected": True,
    },
    {
        "id": "jurisdiction",
        "title": "JURISDICTION",
        "description": (
            "All and any disputes or differences arising out of or touching order "
            "shall be decided by courts or Tribunals situated in Hyderabad & "
            "Secunderabad only. No suit or other legal proceedings shall be "
            "instituted elsewhere."
        ),
        "selected": True,
    },
    {
        "id": "acknowledgement",
        "title": "ACKNOWLEDGEMENT",
        "description": (
            "Please acknowledge the receipt of this order with your confirmation of "
            "its acceptance and the extra copy enclosed may please be returned by "
            "signing on each and every page in token of your acceptance."
        ),
        "selected": True,
    },
]

REVIEW_WARNINGS = [
    "Clause 7 refers to Force Majeure clause 10; Force Majeure is clause 8.",
    "Clauses 11 and 12 duplicate the risk wording.",
    "The 28 December 2026 delivery date is historical.",
    "The 50% advance and balance-before-dispatch payment terms are historical.",
    "The penalty wording refers both to each part-week and rounding to the nearest week.",
    "Freight and insurance responsibilities across clauses 2, 10 and 15 should be checked together.",
    "The subject refers to outdoor panels while reference materials include indoor and outdoor panels.",
    "The reference material contains inconsistent current/fault-rating notation.",
    "Company registration identifiers require verification.",
    "Some contractual wording was unclear in the scanned source and requires authorized review.",
]


DEFAULT_SETTINGS = {
    "company": DEFAULT_COMPANY,
    "defaultSalutation": "Dear Sir,",
    "defaultIntroduction": (
        "We are pleased to issue a work order for supply of 11KV HT VCB Panel Boards"
    ),
    "closingParagraphs": DEFAULT_CLOSINGS,
    "terms": DEFAULT_TERMS,
}
