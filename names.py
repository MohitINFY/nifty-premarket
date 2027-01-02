"""How headlines name each stock. NSE's list uses abbreviations ("DIXON TECHNO (INDIA) LTD")
that news search does not match. Format: SYMBOL=name|other name. Add new F&O stocks here."""
_TEXT = """
ADANIENSOL=Adani Energy;ADANIPOWER=Adani Power;AMBER=Amber Enterprises;AMBUJACEM=Ambuja Cements|Ambuja
ANGELONE=Angel One;APLAPOLLO=APL Apollo;APOLLOHOSP=Apollo Hospitals;ASIANPAINT=Asian Paints;AUBANK=AU Small Finance Bank|AU Bank
AUROPHARMA=Aurobindo Pharma|Aurobindo;AXISBANK=Axis Bank;ABB=ABB India|ABB;BIOCON=Biocon;360ONE=360 ONE;ACUTAAS=Acutaas
BLUESTARCO=Blue Star;BOSCHLTD=Bosch;ADANIGREEN=Adani Green;BPCL=BPCL|Bharat Petroleum;ALKEM=Alkem
CHOLAFIN=Cholamandalam|Chola;APARINDS=Apar Industries;CONCOR=Container Corporation|Concor;CROMPTON=Crompton
CUB=City Union Bank;ABCAPITAL=Aditya Birla Capital;CUMMINSIND=Cummins India|Cummins;DELHIVERY=Delhivery
DMART=Avenue Supermarts|DMart;ASTRAL=Astral;DRREDDY=Dr Reddy's|Dr. Reddy's|Dr Reddy;EICHERMOT=Eicher Motors|Eicher
FORTIS=Fortis;GLENMARK=Glenmark;BAJAJ-AUTO=Bajaj Auto;BAJAJFINSV=Bajaj Finserv;HAVELLS=Havells;BAJFINANCE=Bajaj Finance
HEROMOTOCO=Hero MotoCorp;BEL=Bharat Electronics|BEL;BHEL=BHEL;ANANDRATHI=Anand Rathi Wealth|Anand Rathi
HINDZINC=Hindustan Zinc;ICICILIFE=ICICI Prudential Life|ICICI Pru;IDFCFIRSTB=IDFC First;BRITANNIA=Britannia
INDUSTOWER=Indus Towers;BSE=BSE Ltd|BSE shares|BSE share|BSE stock;CANBK=Canara Bank;CGPOWER=CG Power;IOC=Indian Oil|IOC
JINDALSTEL=Jindal Steel;CIPLA=Cipla;JSWENERGY=JSW Energy;COALINDIA=Coal India;KALYANKJIL=Kalyan Jewellers
COCHINSHIP=Cochin Shipyard;ADANIENT=Adani Enterprises;KAYNES=Kaynes;COLPAL=Colgate-Palmolive|Colgate;KPITTECH=KPIT
LICI=LIC|Life Insurance Corporation;COROMANDEL=Coromandel;LT=Larsen & Toubro|Larsen|L&T;LUPIN=Lupin;ASHOKLEY=Ashok Leyland
DABUR=Dabur;MAZDOCK=Mazagon Dock;DATAPATTNS=Data Patterns;DIVISLAB=Divi's Laboratories|Divi's|Divis
NAVINFLUOR=Navin Fluorine;NHPC=NHPC;NTPC=NTPC;DIXON=Dixon Technologies|Dixon;ADANIPORTS=Adani Ports;ATHERENERG=Ather
PAGEIND=Page Industries;PATANJALI=Patanjali Foods|Patanjali;PAYTM=Paytm|One 97;ENRIN=Siemens Energy;ETERNAL=Eternal|Zomato
PGEL=PG Electroplast;FORCEMOT=Force Motors;GAIL=GAIL;PIDILITIND=Pidilite;PIIND=PI Industries;PNBHOUSING=PNB Housing
GODREJCP=Godrej Consumer;RADICO=Radico;RECLTD=REC Ltd|REC shares|REC share|REC stock;GRASIM=Grasim;RVNL=RVNL|Rail Vikas
GVT&D=GE Vernova;HAL=Hindustan Aeronautics|HAL;SAIL=SAIL shares|SAIL share|SAIL stock|Steel Authority;SBILIFE=SBI Life
HCLTECH=HCLTech|HCL Tech|HCL Technologies;SBIN=State Bank of India|SBI;BANDHANBNK=Bandhan Bank;BANKBARODA=Bank of Baroda
HDFCBANK=HDFC Bank;SONACOMS=Sona BLW|Sona Comstar;SRF=SRF;SUPREMEIND=Supreme Industries;HDFCLIFE=HDFC Life;SWIGGY=Swiggy
SYRMA=Syrma;BHARATFORG=Bharat Forge;TATAELXSI=Tata Elxsi;HINDALCO=Hindalco;TRENT=Trent;HINDPETRO=HPCL|Hindustan Petroleum
HINDUNILVR=Hindustan Unilever|HUL;TVSMOTOR=TVS Motor;HYUNDAI=Hyundai Motor India|Hyundai India;UPL=UPL;ICICIBANK=ICICI Bank
VBL=Varun Beverages;VOLTAS=Voltas;INDHOTEL=Indian Hotels;INDIGO=IndiGo|InterGlobe;INDUSINDBK=IndusInd;INFY=Infosys
BANKINDIA=Bank of India;IRFC=IRFC;BDL=Bharat Dynamics;ITC=ITC;BHARTIARTL=Bharti Airtel|Airtel;JIOFIN=Jio Financial
KARURVYSYA=Karur Vysya;KEI=KEI Industries;KFINTECH=KFin;KOTAKBANK=Kotak Mahindra Bank|Kotak Bank;CAMS=CAMS|Computer Age
LAURUSLABS=Laurus;CDSL=CDSL;LODHA=Lodha;LTF=L&T Finance;LTM=LTM|LTIMindtree;MAHABANK=Bank of Maharashtra;MANKIND=Mankind Pharma
MARICO=Marico;MARUTI=Maruti;MCX=MCX;DLF=DLF;MOTHERSON=Motherson;MPHASIS=Mphasis;NATIONALUM=Nalco|National Aluminium
NAUKRI=Info Edge;NBCC=NBCC;NESTLEIND=Nestle India|Nestle;NMDC=NMDC;NYKAA=Nykaa;GODFRYPHLP=Godfrey Phillips;ONGC=ONGC
PERSISTENT=Persistent Systems;PFC=Power Finance Corporation|PFC;PNB=Punjab National Bank|PNB;POLICYBZR=PB Fintech|Policybazaar
RELIANCE=Reliance Industries|RIL;SBICARD=SBI Card;SUNPHARMA=Sun Pharma;TATACONSUM=Tata Consumer;TATAPOWER=Tata Power
INDIANB=Indian Bank;TATASTEEL=Tata Steel;TECHM=Tech Mahindra;TORNTPHARM=Torrent Pharma;ULTRACEMCO=UltraTech
UNIONBANK=Union Bank of India|Union Bank;UNITDSPR=United Spirits;UNOMINDA=Uno Minda;JSWSTEEL=JSW Steel;COFORGE=Coforge
VEDL=Vedanta;WAAREEENER=Waaree Energies;WIPRO=Wipro;ZYDUSLIFE=Zydus;MANAPPURAM=Manappuram;GMRAIRPORT=GMR Airports
GODREJPROP=Godrej Properties;HDFCAMC=HDFC AMC;ICICIGI=ICICI Lombard;OBEROIRLTY=Oberoi Realty;PHOENIXLTD=Phoenix Mills
POWERGRID=Power Grid;PREMIERENE=Premier Energies;PRESTIGE=Prestige Estates;RBLBANK=RBL Bank;MOTILALOFS=Motilal Oswal
MUTHOOTFIN=Muthoot Finance;SHRIRAMFIN=Shriram Finance;NAM-INDIA=Nippon Life India|Nippon AMC;SOLARINDS=Solar Industries
SUZLON=Suzlon;TIINDIA=Tube Investments;TITAN=Titan;UJJIVANSFB=Ujjivan;POWERINDIA=Hitachi Energy;POLYCAB=Polycab
SHREECEM=Shree Cement;TCS=TCS|Tata Consultancy;VMM=Vishal Mega Mart;FEDERALBNK=Federal Bank;MAXHEALTH=Max Healthcare
JUBLFOOD=Jubilant FoodWorks;LICHSGFIN=LIC Housing;M&M=Mahindra & Mahindra|M&M;OIL=Oil India;SIEMENS=Siemens
PETRONET=Petronet LNG;TMPV=Tata Motors;MFSL=Max Financial;SAGILITY=Sagility;OFSS=Oracle Financial|OFSS;IDEA=Vodafone Idea
YESBANK=Yes Bank;CUPID=Cupid;GROWW=Groww|Billionbrains;HBLENGINE=HBL Engineering;LENSKART=Lenskart;LLOYDSME=Lloyds Metals
MEESHO=Meesho;TDPOWERSYS=TD Power;WOCKPHARMA=Wockhardt
"""
NAMES = {s: v.split("|") for s, v in (x.split("=", 1) for x in _TEXT.replace("\n", ";").split(";") if x)}
