Companies Search to get xtml files for SIC 25990, West Midlands.
https://find-and-update.company-information.service.gov.uk/advanced-search/get-results?registeredOfficeAddress=west+midlands&incorporationFromDay=&incorporationFromMonth=&incorporationFromYear=&incorporationToDay=&incorporationToMonth=&incorporationToYear=&status=active&sicCodes=25990&dissolvedFromDay=&dissolvedFromMonth=&dissolvedFromYear=&dissolvedToDay=&dissolvedToMonth=&dissolvedToYear=&page=1


Requires: pip install openai
Set your API key: set OPENAI_API_KEY=your-key-here  (Windows)
                  export OPENAI_API_KEY=your-key-here (Mac/Linux)

Usage:

    python .\fillingsparser.py .\xhtml\ 	#extract fields from xhtmlt to json (extracted_fields.json)
    python llm_mapper.py                        # map all unique fields
    python llm_mapper.py --apply                # apply validated mapping to all companies
    python review.py 				# assign codes with IGNORE to existing codes / create new codes
    python CompanyClass.py 			# creates a Company class with attributes of each field

To add:
Some companies xhtml file does not have tag that says company name, can be fixed by reading id from xhtml file name
Compare changes from multiple years, do analysis and prediction based on changes, comparison with other of same sector


