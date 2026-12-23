const SHEET_URL = "https://script.google.com/macros/s/AKfycbxjDVIB52kQD7liMwXesoyYDlgDpzIKSoVx1ZPb1LYJCjdSIjS2UObPb7i0t88yCQaK/exec";

const initialJobsData = [
    {
        "id": 1,
        "company": "MENTOR",
        "location": "Erkrath, Germany",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL"],
        "subcategory2": ["ELECTRONIC COMPONENTS"],
        "tab": "cold",
        "description": "Integrated lighting solutions and precision HMI components.",
        "requirements": "Background in electrical engineering or industrial design might be expected. German or English skills could be a plus.",
        "contact": "",
        "link": "https://www.mentor.de.com"
    },
    {
        "id": 2,
        "company": "2N TELEKOMUNIKACE",
        "location": "Prague, Czechia",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL"],
        "subcategory2": ["TELECOMMUNICATIONS"],
        "tab": "cold",
        "description": "IP-based door intercoms and access control systems.",
        "requirements": "Experience in IP networking or telecommunications might be required. Czech or English language skills could be a plus.",
        "contact": "",
        "link": "https://www.2n.com"
    },
    {
        "id": 3,
        "company": "ABN",
        "location": "Neuenstadt, Germany",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL"],
        "subcategory2": ["ELECTRICAL DISTRIBUTION"],
        "tab": "cold",
        "description": "Electrical distribution systems and switchgear/meter panels.",
        "requirements": "Studies in electrical distribution or switchgear design might be needed. German proficiency could be a plus.",
        "contact": "",
        "link": "https://www.abn-electro.com"
    },
    {
        "id": 4,
        "company": "ACCORDIA",
        "location": "Thessaloniki, Greece",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL"],
        "subcategory2": ["CABLE MANUFACTURING"],
        "tab": "cold",
        "description": "KNX-certified and coaxial cable manufacturing for building automation.",
        "requirements": "Knowledge of building automation or cabling systems might be required. Greek language skills could be a plus.",
        "contact": "",
        "link": "https://www.accordia.gr"
    },
    {
        "id": 5,
        "company": "ADD BULGARIA",
        "location": "Plovdiv, Bulgaria",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL", "COMPUTER", "SOFTWARE"],
        "subcategory2": ["IOT / ENERGY"],
        "tab": "cold",
        "description": "Smart monitoring and IoT solutions for energy and city infrastructures.",
        "requirements": "Experience in IoT or embedded systems might be expected. English proficiency is expected; Bulgarian could be a plus.",
        "contact": "",
        "link": "https://www.add-bg.com"
    },
    {
        "id": 6,
        "company": "AJAX SYSTEMS",
        "location": "Ukraine, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRONICS", "SOFTWARE", "MANAGEMENT", "INDUSTRIAL"],
        "subcategory2": [],
        "tab": "cold",
        "description": "A European tech company and major manufacturer of professional security systems and smart home devices.",
        "requirements": "Background in electronics, software engineering, or IoT. Good command of English.",
        "contact": "",
        "link": "https://ajax.systems/"
    },
    {
        "id": 7,
        "company": "ARLINE",
        "location": "Italy",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL"],
        "subcategory2": ["INDUSTRIAL"],
        "tab": "cold",
        "description": "Italian manufacturer specializing in cable entry probes, fiberglass rods, and industrial cable pulling systems.",
        "requirements": "Studies in electrical or industrial engineering. Basic knowledge of Italian is a plus.",
        "contact": "",
        "link": "https://www.arline.it/"
    },
    {
        "id": 8,
        "company": "ASSA ABLOY SICHERHEITSTECHNIK",
        "location": "Germany, International",
        "category": "ENGINEERING",
        "subcategory": ["MECHANICAL"],
        "subcategory2": ["ELECTRICAL"],
        "tab": "cold",
        "description": "Global leader in access solutions, focusing on electronic locks, security doors, and biometrics.",
        "requirements": "Background in mechatronics, mechanical, or electrical engineering.",
        "contact": "",
        "link": "https://www.assaabloy.com/de/de"
    },
    {
        "id": 9,
        "company": "AY-KA ELEKTRIK EMLAK INSAAT",
        "location": "Türkiye",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL"],
        "subcategory2": [],
        "tab": "cold",
        "description": "Turkish company operating in the electrical materials sector, providing diverse electrical installation products.",
        "requirements": " Background in electrical engineering. Turkish language skills may required.",
        "contact": "",
        "link": "https://www.aykaelektrik.com.tr/"
    },
    {
        "id": 10,
        "company": "BACNET INTEREST GROUP EUROPE E.V",
        "location": "Germany",
        "category": "ENGINEERING",
        "subcategory": ["COMPUTER", "AUTOMATION", "SOFTWARE", "IOT"],
        "subcategory2": ["ELECTRICAL"],
        "tab": "cold",
        "description": "European association promoting the BACnet communication protocol for smart building automation.",
        "requirements": "Understanding of building automation, IoT, and network protocols.",
        "contact": "",
        "link": "https://big-eu.org/"
    },
    {
        "id": 11,
        "company": "BALS ELEKTROTECHNIK",
        "location": "Germany",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL"],
        "subcategory2": ["INDUSTRIAL"],
        "tab": "cold",
        "description": "German manufacturer of industrial plugs, sockets, and power distribution systems for the global market.",
        "requirements": "Knowledge in electrical engineering or industrial manufacturing.",
        "contact": "",
        "link": "https://www.bals.com/de/home"
    },
    {
        "id": 12,
        "company": "BATTERY-KUTTER",
        "location": "Germany",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL"],
        "subcategory2": [],
        "tab": "cold",
        "description": "Specialist in battery technology, offering solutions for UPS systems, energy storage, and emergency lighting.",
        "requirements": "Studies in electrical engineering or energy systems. Interest in battery tech.",
        "contact": "",
        "link": "https://www.battery-kutter.de/"
    },
    {
        "id": 13,
        "company": "BENDER",
        "location": "Germany",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL"],
        "subcategory2": ["ELECTRONICS"],
        "tab": "cold",
        "description": "Globally active company producing advanced electrical safety equipment and insulation monitoring devices.",
        "requirements": "Background in electrical engineering or electronics. Knowledge of power systems.",
        "contact": "",
        "link": "https://www.bender.de/"
    },
    {
        "id": 14,
        "company": "BENDER & WIRTH & CO",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "SALES"],
        "subcategory2": ["MECHANICAL"],
        "tab": "cold",
        "description": "Manufacturer of lampholders, LED connectors, and high-quality electrical connecting systems for the lighting industry.",
        "requirements": "Background in electrical, mechanical engineering, or technical sales might be needed. German language skills could be a plus.",
        "contact": "",
        "link": "https://www.bender-wirth.de/"
    },
    {
        "id": 15,
        "company": "BIHL + WIEDEMANN",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MANAGEMENT"],
        "subcategory2": ["SOFTWARE"],
        "tab": "cold",
        "description": "Provider of automation solutions and safety technology, specializing in AS-Interface networks.",
        "requirements": "Studies in automation, software development, or business management may be required. English proficiency is a must, German language skills might be required",
        "contact": "",
        "link": "https://www.bihl-wiedemann.de/"
    },
    {
        "id": 16,
        "company": "BIMER ELECTRIC",
        "location": "Italy, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "SALES"],
        "subcategory2": ["INDUSTRIAL"],
        "tab": "cold",
        "description": "Manufacturer focused on energy distribution equipment and busbar trunking systems for industrial applications.",
        "requirements": "Background in electrical engineering, power distribution, or technical sales might be expected. Italian language skills may be required.",
        "contact": "",
        "link": "https://www.bimerelectric.com/"
    },
    {
        "id": 17,
        "company": "BIRD HOME AUTOMATION",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["COMPUTER", "MANAGEMENT"],
        "subcategory2": ["SOFTWARE", "SALES"],
        "tab": "cold",
        "description": "Pioneer in smart home technology, developing IP video intercoms and access control systems under the DoorBird brand.",
        "requirements": "Experience in software development, IoT, or sales management could be a plus. English proficiency might be needed.",
        "contact": "",
        "link": "https://www.doorbird.com/"
    },
    {
        "id": 18,
        "company": "BOTT",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["INDUSTRIAL", "MANAGEMENT"],
        "subcategory2": ["MECHANICAL"],
        "tab": "cold",
        "description": "International provider of integrated solutions for vehicle outfitting, workplace storage, and digitally connected workstations.",
        "requirements": "Studies in industrial design, mechanical engineering, or business administration may be required. German language skills could be beneficial.",
        "contact": "",
        "link": "https://www.bott.com/"
    },
    {
        "id": 19,
        "company": "HUGO BRENNENSTUHL & CO",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "SALES"],
        "subcategory2": ["ELECTRONICS"],
        "tab": "cold",
        "description": "Major European supplier in power distribution, lighting supply, and smart home solutions for professional and DIY use.",
        "requirements": "Background in electrical engineering, electronics, or international sales could be a plus. English or German proficiency might be needed.",
        "contact": "",
        "link": "https://www.brennenstuhl.com/"
    },
    {
        "id": 20,
        "company": "CHAUVIN ARNOUX",
        "location": "France, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MANAGEMENT"],
        "subcategory2": ["ELECTRONICS", "SALES"],
        "tab": "cold",
        "description": "Global specialist in portable measurement equipment, electrical testers, and energy optimization systems. (GmbH is the German branch of the French HQ).",
        "requirements": "Degree in electrical engineering, electronics, or technical management may be expected. English or German language skills could be required.",
        "contact": "",
        "link": "https://www.chauvin-arnoux.com/"
    },
    {
        "id": 21,
        "company": "CIMCO WERKZEUGE",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["MECHANICAL", "SALES"],
        "subcategory2": ["INDUSTRIAL"],
        "tab": "cold",
        "description": "Renowned manufacturer of high-quality tools tailored for professionals in the electrical industry.",
        "requirements": "Background in mechanical engineering, industrial design, or technical sales might be needed. German proficiency could be a plus.",
        "contact": "",
        "link": "https://www.cimco.de/"
    },
    {
        "id": 22,
        "company": "CITEL ELECTRONICS",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "SALES"],
        "subcategory2": ["ELECTRONICS"],
        "tab": "cold",
        "description": "Global specialist in manufacturing surge protectors for various electrical, data, and RF applications.",
        "requirements": "Degree in electrical engineering, electronics, or business management may be expected. English or German language skills could be required.",
        "contact": "",
        "link": "https://citel.de/"
    },
    {
        "id": 23,
        "company": "DAHUA TECHNOLOGY",
        "location": "China, International, Europe",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["COMPUTER", "ELECTRONICS"],
        "subcategory2": ["SALES", "SOFTWARE"],
        "tab": "cold",
        "description": "World-leading video-centric smart IoT solution and service provider with a massive global presence.",
        "requirements": "Experience in computer science, software engineering, or B2B tech sales could be beneficial. English proficiency might be needed.",
        "contact": "",
        "link": "https://www.dahuasecurity.com/"
    },
    {
        "id": 24,
        "company": "DKC EUROPE S.R.L",
        "location": "Italy, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MANAGEMENT"],
        "subcategory2": ["INDUSTRIAL", "SALES"],
        "tab": "cold",
        "description": "Major producer of cable management systems, metal cabinets, and power distribution solutions.",
        "requirements": "Studies in electrical engineering, industrial manufacturing, or business management may be required. Italian or English skills could be a plus.",
        "contact": "",
        "link": "https://www.dkceurope.com/"
    },
    {
        "id": 25,
        "company": "DOCTER OPTICS SE",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["MECHANICAL", "SALES"],
        "subcategory2": ["INDUSTRIAL"],
        "tab": "cold",
        "description": "Innovative manufacturer of optical components and systems, heavily involved in automotive lighting and biometric technologies.",
        "requirements": "Background in optics, mechanical engineering, or technical sales might be expected. German language skills could be a plus.",
        "contact": "",
        "link": "https://www.docteroptics.com/"
    },
    {
        "id": 26,
        "company": "DOYMA & CO",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["CIVIL", "MECHANICAL"],
        "subcategory2": ["SALES"],
        "tab": "cold",
        "description": "Leading developer of sealing and fire protection systems for pipes and cables passing through building structures.",
        "requirements": "Knowledge of civil engineering, mechanical systems, or B2B sales might be needed. German proficiency could be expected.",
        "contact": "",
        "link": "https://www.doyma.de/"
    },
    {
        "id": 27,
        "company": "DREES",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "SALES"],
        "subcategory2": ["ELECTRONICS"],
        "tab": "cold",
        "description": "Specialist in modern lighting technology, offering customized LED solutions and electronic components.",
        "requirements": "Studies in electrical engineering, electronics, or business administration may be required. English or German skills could be beneficial.",
        "contact": "",
        "link": "https://drees-gmbh.eu/"
    },
    {
        "id": 28,
        "company": "ELEKTROTECHNISCHE WERKE FRITZ DRIESCHER & SÖHNE",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MANAGEMENT"],
        "subcategory2": ["INDUSTRIAL"],
        "tab": "cold",
        "description": "Well-established provider of medium and low voltage switchgears and switching devices for power distribution.",
        "requirements": "Background in electrical engineering, power systems, or industrial management might be expected. German language skills could be a plus.",
        "contact": "",
        "link": "https://www.driescher.de/"
    },
    {
        "id": 29,
        "company": "EAE ELECTRIC",
        "location": "Türkiye, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "INDUSTRIAL", "LIGHTING"],
        "subcategory2": ["SALES", "MANAGEMENT"],
        "tab": "cold",
        "description": "Prominent manufacturer of busbar power distribution systems, cable trays, and lighting solutions globally.",
        "requirements": "Degree in electrical or industrial engineering, or international business could be needed. English and Turkish proficiency may be expected.",
        "contact": "",
        "link": "https://www.eaeelectric.com/"
    },
    {
        "id": 30,
        "company": "EATON",
        "location": "Ireland, Usa, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MECHANICAL"],
        "subcategory2": ["SOFTWARE", "MANAGEMENT"],
        "tab": "cold",
        "description": "Global power management company providing energy-efficient solutions for electrical, hydraulic, and mechanical power.",
        "requirements": "Experience in electrical engineering, mechanical systems, or corporate management might be needed. English proficiency is likely required.",
        "contact": "",
        "link": "https://www.eaton.com/"
    },
    {
        "id": 31,
        "company": "ELDOLED B.V",
        "location": "Netherlands, Usa, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "ELECTRONICS"],
        "subcategory2": ["SOFTWARE", "SALES"],
        "tab": "cold",
        "description": "World leader in intelligent LED drivers, focusing on smooth dimming and integration with DALI and DMX protocols for architectural and cinematic lighting.",
        "requirements": "Background in electrical engineering, embedded electronics, or technical sales might be needed. English language skills could be a plus.",
        "contact": "",
        "link": "https://www.eldoled.com/"
    },
    {
        "id": 32,
        "company": "ELEQ",
        "location": "Netherlands, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MANAGEMENT"],
        "subcategory2": ["INDUSTRIAL"],
        "tab": "cold",
        "description": "Manufacturer of current transformers, voltage transformers, and connection boxes for the professional energy market.",
        "requirements": "Studies in electrical engineering or energy systems may be required. English or Dutch proficiency could be beneficial.",
        "contact": "",
        "link": "https://www.eleq.com/"
    },
    {
        "id": 33,
        "company": "ELETTROCANALI S.P.A",
        "location": "Italy, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MECHANICAL"],
        "subcategory2": ["INDUSTRIAL", "SALES"],
        "tab": "cold",
        "description": "Italian manufacturer specializing in electrical installation systems, trunking, and enclosures for industrial use.",
        "requirements": "Background in mechanical engineering, electrical systems, or B2B sales might be expected. Italian or English language skills may be required.",
        "contact": "",
        "link": "https://www.elettrocanali.com/"
    },
    {
        "id": 34,
        "company": "ELSTEEL",
        "location": "Denmark, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MECHANICAL"],
        "subcategory2": ["INDUSTRIAL"],
        "tab": "cold",
        "description": "Global supplier of low voltage panel boards, motor control centers, and highly modular electrical enclosures.",
        "requirements": "Degree in electrical or mechanical engineering could be needed. English language skills are likely expected.",
        "contact": "",
        "link": "https://www.elsteel.com/"
    },
    {
        "id": 35,
        "company": "ERKA KABLO",
        "location": "Türkiye, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "INDUSTRIAL"],
        "subcategory2": ["SALES"],
        "tab": "cold",
        "description": "Manufacturer producing a wide range of low voltage power cables, industrial data cables, and specialized wiring.",
        "requirements": "Background in electrical engineering or technical sales might be needed. Turkish and English language skills could be a plus.",
        "contact": "",
        "link": "https://www.erkakablo.com.tr/"
    },
    {
        "id": 36,
        "company": "ESAVE",
        "location": "Switzerland, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "COMPUTER"],
        "subcategory2": ["SOFTWARE", "SALES"],
        "tab": "cold",
        "description": "Swiss company developing intelligent, IoT-based control systems and microcontroller-driven networks for smart street lighting.",
        "requirements": "Experience in IoT embedded systems, software development, or electrical engineering may be expected. English or German proficiency could be beneficial.",
        "contact": "",
        "link": "https://www.esaveag.com/"
    },
    {
        "id": 37,
        "company": "ETI D.O.O",
        "location": "Slovenia, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "INDUSTRIAL"],
        "subcategory2": ["MANAGEMENT"],
        "tab": "cold",
        "description": "Leading European provider of products and services in the field of electrical installations, fuses, and switchgear.",
        "requirements": "Studies in electrical engineering, power distribution, or business management might be required. English proficiency could be needed.",
        "contact": "",
        "link": "https://www.etigroup.eu/"
    },
    {
        "id": 38,
        "company": "EURO TECH GYÁRTÓ ÉS KERESKEDELMI KFT",
        "location": "Hungary, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRONICS", "COMPUTER", "SOFTWARE"],
        "subcategory2": ["SALES"],
        "tab": "cold",
        "description": "Hungarian company supplying security technology, CCTV, access control, and IT infrastructure solutions.",
        "requirements": "Background in computer science, electronics, or IT sales may be expected. English or Hungarian language skills could be a plus.",
        "contact": "",
        "link": "https://www.eurotech.hu/"
    },
    {
        "id": 39,
        "company": "F-TRONIC",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MECHANICAL"],
        "subcategory2": ["SALES"],
        "tab": "cold",
        "description": "Innovative German manufacturer of electrical installation systems, smart meter cabinets, and distribution boards.",
        "requirements": "Degree in electrical engineering, mechanical systems, or B2B sales might be needed. German language skills could be expected.",
        "contact": "",
        "link": "https://www.f-tronic.de/"
    },
    {
        "id": 40,
        "company": "GBE S.P.A",
        "location": "Italy, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "INDUSTRIAL"],
        "subcategory2": ["MANAGEMENT"],
        "tab": "cold",
        "description": "Italian company specializing in the production of cast resin and oil-filled transformers and reactors for diverse industrial applications.",
        "requirements": "Background in electrical engineering, power systems, or industrial management could be a plus. Italian or English proficiency might be required.",
        "contact": "",
        "link": "https://www.gbeonline.com/"
    },
    {
        "id": 41,
        "company": "G. ELETTRIC",
        "location": "Italy",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MECHANICAL", "AUTOMATION"],
        "subcategory2": ["INDUSTRIAL"],
        "tab": "cold",
        "description": "Italian engineering firm focused on the design, wiring, and manufacturing of electrical panels and industrial automation solutions.",
        "requirements": "Studies in electrical engineering or industrial automation may be required. Italian language skills could be highly beneficial.",
        "contact": "",
        "link": "https://www.gelettric.it/"
    },
    {
        "id": 42,
        "company": "GEZE",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["MECHANICAL", "ELECTRICAL", "LIGHTING"],
        "subcategory2": ["SALES", "MANAGEMENT"],
        "tab": "cold",
        "description": "Global developer of smart building automation, integrating safety technology and automatic doors with KNX and BMS platforms.",
        "requirements": "Experience in mechanical engineering, smart buildings, or international sales might be needed. German or English proficiency could be expected.",
        "contact": "",
        "link": "https://www.geze.com/"
    },
    {
        "id": 43,
        "company": "GIGAHERTZ OPTIK",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "MECHANICAL", "LIGHTING"],
        "subcategory2": ["ELECTRONICS"],
        "tab": "cold",
        "description": "Manufacturer of precise light measurement instruments and spectroradiometers, ideal for technical lighting and photometric analysis.",
        "requirements": "Background in optical engineering, electronics, or physical sciences may be expected. German or English language skills could be a plus.",
        "contact": "",
        "link": "https://www.gigahertz-optik.de/"
    },
    {
        "id": 44,
        "company": "GL OPTIC",
        "location": "Poland, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "ELECTRONICS", "LIGHTING"],
        "subcategory2": ["COMPUTER", "SALES"],
        "tab": "cold",
        "description": "Provider of smart spectrometers and light measurement solutions, highly relevant for testing LED arrays and industrial lighting systems.",
        "requirements": "Degree in optical tech, electrical engineering, or software development could be beneficial. English proficiency might be needed.",
        "contact": "",
        "link": "https://gloptic.com/"
    },
    {
        "id": 45,
        "company": "GMP",
        "location": "France, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["MECHANICAL", "INDUSTRIAL"],
        "subcategory2": ["SALES"],
        "tab": "cold",
        "description": "French company involved in industrial equipment, technical manufacturing solutions, and automated systems for various engineering sectors.",
        "requirements": "Studies in mechanical engineering, industrial management, or technical sales may be required. French language skills could be a big plus.",
        "contact": "",
        "link": "https://www.gmp.fr/"
    },
    {
        "id": 46,
        "company": "FRIEDRICH GÖHRINGER ELEKTROTECHNIK",
        "location": "Germany",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "INDUSTRIAL", "LIGHTING"],
        "subcategory2": ["MANAGEMENT"],
        "tab": "cold",
        "description": "German specialist in advanced electrical installations, distribution technology, and commercial indoor/outdoor lighting systems.",
        "requirements": "Background in electrical engineering or technical project management might be expected. German language skills are likely required.",
        "contact": "",
        "link": "https://www.goehringer.de/"
    },
    {
        "id": 47,
        "company": "GOSSEN FOTO- UND LICHTMESSTECHNIK",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRONICS", "MECHANICAL", "LIGHTING"],
        "subcategory2": ["SALES"],
        "tab": "cold",
        "description": "Renowned manufacturer of precision illuminance meters and light testing gear for professional cinematography, architecture, and industry.",
        "requirements": "Experience in electronics, embedded design, or technical sales could be a plus. German or English proficiency might be needed.",
        "contact": "",
        "link": "https://www.gossen-photo.de/"
    },
    {
        "id": 48,
        "company": "GRAPHISOFT DEUTSCHLAND",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["COMPUTER", "SOFTWARE"],
        "subcategory2": ["CIVIL", "SALES"],
        "tab": "cold",
        "description": "German branch of the global software company developing Archicad, the industry-leading BIM software for architectural design.",
        "requirements": "Studies in computer science, software engineering, or civil engineering may be required. German language skills could be beneficial.",
        "contact": "",
        "link": "https://graphisoft.com/de"
    },
    {
        "id": 49,
        "company": "HAGER VERTRIEBSGESELLSCHAFT MBH & CO",
        "location": "Germany, International",
        "category": "ENGINEERING, BUSINESS",
        "subcategory": ["ELECTRICAL", "ELECTRONICS", "LIGHTING"],
        "subcategory2": ["SOFTWARE", "MANAGEMENT"],
        "tab": "cold",
        "description": "Global provider of solutions for electrical installations, smart home building automation, and KNX-based energy management.",
        "requirements": "Background in electrical engineering, IoT software, or business administration might be expected. English or German proficiency could be required.",
        "contact": "",
        "link": "https://www.hager.de/"
    },
    {
        "id": 50,
        "company": "HAKEL SPOL. S R.O",
        "location": "Czechia, International",
        "category": "ENGINEERING",
        "subcategory": ["ELECTRICAL"],
        "subcategory2": ["HARDWARE"],
        "tab": "cold",
        "description": "Czech manufacturer specializing in surge protection devices (SPDs) and insulation monitoring for power grids and telecommunications.",
        "requirements": "Background in electrical engineering or hardware design might be expected. English or Czech proficiency could be a plus.",
        "contact": "",
        "link": "https://www.hakel.com/"
    }
];

let jobsData = []; 
let currentTab = 'cold'; 
let currentPage = 1;
const itemsPerPage = 50;
let currentFilteredJobs = [];
let currentOpenJobId = null;

let savedJobs = JSON.parse(localStorage.getItem('savedJobs')) || [];
savedJobs = savedJobs.filter(id => id !== null && id !== undefined && !isNaN(id));
localStorage.setItem('savedJobs', JSON.stringify(savedJobs));

const jobContainer = document.getElementById('job-container');
const tabButtons = document.querySelectorAll('.tab-btn');
const savedCount = document.getElementById('saved-count');
const companiesCount = document.getElementById('companies-count');
const themeToggle = document.getElementById('theme-toggle');
const moonIcon = document.getElementById('moon-icon');
const sunIcon = document.getElementById('sun-icon');
const modal = document.getElementById('job-modal');
const modalOverlay = document.querySelector('.modal-overlay');
const closeModalBtn = document.getElementById('close-modal');
const modalBody = document.getElementById('modal-body');

// Metinleri düzgün formatlamak için (Örn: IOT, IT gibi kısaltmaları korur)
function toTitleCase(str) {
    if (!str) return "";
    const acronyms = ["IT", "IOT", "AI", "UX", "UI", "PR", "HR", "R&D", "B2B", "NGO", "3D", "5G", "AV", "EV"];
    return str.split(' ').map(word => {
        if(!word) return "";
        if (acronyms.includes(word.toUpperCase())) return word.toUpperCase();
        return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
    }).join(' ');
}

function toSentenceCase(str) {
    if (!str) return "";
    if (str === str.toUpperCase()) {
        str = str.toLowerCase();
    }
    return str.charAt(0).toUpperCase() + str.slice(1);
}

// Tablodan gelen her değer sayfaya düz metin olarak basılır: içinde HTML ya da kod olsa bile
// tarayıcı onu çalıştırmaz, sadece yazı olarak gösterir. innerHTML ile eklenen her tablo
// değeri bu fonksiyondan geçmeli.
function escapeHTML(value) {
    if (value === null || value === undefined) return '';
    return String(value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

// Şirket bağlantısı sadece http(s) adresiyse bağlantı olur. "javascript:" gibi değerler ve
// "[Link Not Found]" gibi adres olmayan yazılar bağlantıya dönüşmez. "www.ornek.com" gibi
// başında http olmayan adreslere https:// eklenir.
function safeLink(value) {
    const link = String(value === null || value === undefined ? '' : value).trim();
    if (/^https?:\/\//i.test(link)) return link;
    if (/^[a-z0-9-]+(\.[a-z0-9-]+)+([\/?#:]|$)/i.test(link)) return 'https://' + link;
    return '';
}

// filter-logic:start
// Alan ve ülke filtresi, bot/scripts/build_pages.py'deki match_fields() ve find_countries() ile aynı
// kuralları kullanır: ana sayfadaki filtre ile /internships/ sayfaları aynı şirketleri bulur. Ayarlar
// index.html'deki internerasmus-filters bloğundan gelir (bot/pages.yaml ve bot/taxonomy.yaml'dan
// üretilir). bot/tests/test_site.py bu bölümü Node ile çalıştırıp sonuçları Python'la karşılaştırır;
// bu yüzden buradaki kod sayfaya (document) dokunmaz.
const ACCENT_REPLACEMENTS = [['ß', 'ss'], ['ı', 'i'], ['ł', 'l'], ['Ł', 'L'], ['ø', 'o'], ['Ø', 'O'],
    ['æ', 'ae'], ['Æ', 'AE'], ['đ', 'd'], ['Đ', 'D']];

function stripAccents(text) {
    let out = String(text);
    ACCENT_REPLACEMENTS.forEach(([from, to]) => { out = out.split(from).join(to); });
    return out.normalize('NFKD').replace(/[\u0300-\u036f]/g, '');
}

// Karşılaştırma biçimi: aksansız, BÜYÜK harf, tek boşluk (Python'daki norm())
function normKey(text) {
    return stripAccents(text).toUpperCase().replace(/\s+/g, ' ').trim();
}

// Arama biçimi: aksansız, küçük harf ("München" ile "munchen" aynı)
function searchKey(text) {
    return stripAccents(text).toLowerCase();
}

function escapeRegExp(text) {
    return text.replace(/[.*+?^$()|[\]{}\\]/g, '\\$&');
}

// "X" bütün kelime olarak, "=X" virgülle ayrılmış değerlerden biri olarak eşleşir (compile_phrase())
function compilePhrase(phrase) {
    const text = String(phrase).trim();
    if (text.startsWith('=')) {
        return { whole: true, re: new RegExp('(?:^|\\| )' + escapeRegExp(normKey(text.slice(1))) + '(?: \\||$)', 'g') };
    }
    return { whole: false, re: new RegExp('(^|[^A-Z0-9])' + escapeRegExp(normKey(text)) + '(?![A-Z0-9])', 'g') };
}

// İfadenin metinde başladığı yer, yoksa -1
function phraseIndex(pattern, text) {
    pattern.re.lastIndex = 0;
    const match = pattern.re.exec(text);
    pattern.re.lastIndex = 0;
    if (!match) return -1;
    return pattern.whole ? match.index : match.index + match[1].length;
}

// İfadelerden herhangi biri metinde geçiyor mu (hız için hepsi tek düzenli ifadede)
function compileAnyPhrase(phrases) {
    const words = [];
    const wholes = [];
    phrases.forEach(phrase => {
        const text = String(phrase).trim();
        if (text.startsWith('=')) {
            wholes.push(escapeRegExp(normKey(text.slice(1))));
        } else {
            words.push(escapeRegExp(normKey(text)));
        }
    });
    const tests = [];
    if (words.length) tests.push(new RegExp('(?:^|[^A-Z0-9])(?:' + words.join('|') + ')(?![A-Z0-9])'));
    if (wholes.length) tests.push(new RegExp('(?:^|\\| )(?:' + wholes.join('|') + ')(?: \\||$)'));
    return text => tests.some(re => re.test(text));
}

// Virgülle ayrılmış hücre (ya da liste) -> değerleri (split_values())
function splitValues(value) {
    const text = Array.isArray(value)
        ? value.filter(v => v !== null && v !== undefined).join(', ')
        : String(value === null || value === undefined ? '' : value);
    return text.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim()
        .split(',').map(v => v.trim()).filter(Boolean);
}

// Değerler " | " ile birleşir: bir ifade iki değerin arasından taşarak eşleşemez (joined())
function joinedKey(values) {
    return values.map(normKey).join(' | ');
}

function prepareFilterSettings(raw) {
    const data = raw && typeof raw === 'object' ? raw : {};
    const list = value => (Array.isArray(value) ? value : []);
    const fields = list(data.fields).map(f => {
        const exclude = list(f.exclude).map(compilePhrase);
        return {
            slug: String(f.slug),
            name: String(f.name),
            requires: list(f.requires).map(String),
            hasTags: list(f.tags).length > 0,
            inCategory: compileAnyPhrase(list(f.categories)),
            inTags: compileAnyPhrase(list(f.tags)),
            strip: text => exclude.reduce((out, p) => out.replace(p.re, p.whole ? ' ' : '$1 '), text)
        };
    });
    const countryPatterns = list(data.countrySpellings)
        .filter(pair => Array.isArray(pair) && pair.length === 2)
        .map(pair => ({ pattern: compilePhrase(pair[0]), name: String(pair[1]) }));
    return {
        fields: fields,
        fieldNames: new Map(fields.map(f => [f.slug, f.name])),
        countries: list(data.countries).map(String),
        countryPatterns: countryPatterns,
        fieldCache: new Map(),
        countryCache: new Map()
    };
}

// Bir şirketin alanları: önce ana kategorisinden, sonra alt kategorilerinden (match_fields()).
// direct: yalnız ana kategoriden gelen alanlar (kartta bunlar gösterilir).
function fieldMatch(category, tags, settings) {
    const catText = joinedKey(splitValues(category));
    const tagText = joinedKey(splitValues(tags));
    const key = catText + '\n' + tagText;
    const cached = settings.fieldCache.get(key);
    if (cached) return cached;
    const direct = settings.fields.filter(f => f.inCategory(f.strip(catText))).map(f => f.slug);
    const found = new Set(direct);
    settings.fields.forEach(f => {
        if (found.has(f.slug) || !f.hasTags) return;
        if (f.requires.length && !f.requires.some(slug => direct.includes(slug))) return;
        if (f.inTags(f.strip(tagText))) found.add(f.slug);
    });
    const result = { fields: settings.fields.filter(f => found.has(f.slug)).map(f => f.slug), direct: direct };
    settings.fieldCache.set(key, result);
    return result;
}

function matchFields(category, tags, settings) {
    return fieldMatch(category, tags, settings).fields;
}

// Konumda geçen ülkeler, metindeki sırasıyla (find_countries())
function findCountries(location, settings) {
    const text = normKey(location);
    const cached = settings.countryCache.get(text);
    if (cached) return cached;
    const hits = [];
    settings.countryPatterns.forEach(({ pattern, name }) => {
        const at = phraseIndex(pattern, text);
        if (at !== -1) hits.push([at, name]);
    });
    hits.sort((a, b) => (a[0] - b[0]) || (a[1] < b[1] ? -1 : (a[1] > b[1] ? 1 : 0)));
    const out = [];
    hits.forEach(hit => { if (!out.includes(hit[1])) out.push(hit[1]); });
    settings.countryCache.set(text, out);
    return out;
}

// Şirket adının sonundaki şirket türü (GmbH, GmbH & Co. KG, Sp. z o.o., B.V., S.A., Ltd. Şti. ...)
// mail şablonunda ve kartta yazılmaz. Adın ortasındaki kelimelere ve büyük/küçük harflere dokunulmaz.
const LEGAL_FORM_RE = new RegExp('[\\s,]+(?:' + [
    '(?:g?gmbh|mbh)(?:\\s*&\\s*co\\.?(?:\\s*(?:kgaa|kg|ohg))?)?', 'ag', 'se', 'kgaa', 'kg', 'ohg', 'gbr', 'e\\.\\s?[vk]\\.?',
    'ug(?:\\s*\\(haftungsbeschränkt\\))?', 'sp\\.?\\s?z\\.?\\s?o\\.?\\s?o\\.?(?:\\s*sp\\.?\\s?k\\.?)?', 'sp\\.?\\s?k\\.?',
    'spol\\.?\\s?s\\s?r\\.?\\s?o\\.?', 's\\.?a\\.?r\\.?l\\.?', 's\\.?a\\.?s\\.?', 's\\.?p\\.?a\\.?', 's\\.?r\\.?l\\.?', 's\\.?r\\.?o\\.?', 's\\.?l\\.?', 's\\.?a\\.?',
    'b\\.?v\\.?', 'n\\.?v\\.?', 'a\\.?[sşŞ]\\.?', 'a\\/s', 'aps', 'ab', 'oyj?', 'kft\\.?', 'lda\\.?',
    'ltd\\.?(?:\\s*[sşŞ]t[iİı]\\.?)?', '[sşŞ]t[iİı]\\.?', '(?:(?:san(?:ayi)?|d[iı][sş])\\.?\\s+)?(?:ve\\s+)?tic(?:aret)?\\.?',
    'limited', 'llc', 'inc\\.?', 'corp\\.?', 'incorporated', 'corporation', 'plc'
].join('|') + ')(?=\\s*\\)?\\s*$)', 'i');

function displayName(raw) {
    let name = String(raw === null || raw === undefined ? '' : raw).replace(/\s+/g, ' ').trim();
    for (let pass = 0; pass < 3; pass++) {
        const shorter = name.replace(LEGAL_FORM_RE, '').replace(/[\s,;:&–-]+$/, '').trim();
        if (!shorter || shorter === name) break;
        name = shorter;
    }
    return name;
}

// Önbellekteki eski kayıtlarda ve 50 örnek satırda ad BÜYÜK harfle durur. Mail şablonu için kelimelerin
// ilk harfi büyük yazılır; 3 harfe kadar kısaltmalar ve rakamlı kelimeler (2N, 3D) olduğu gibi kalır.
const NAME_SMALL_WORDS = ['of', 'and', 'for', 'the', 'de', 'der', 'die', 'das', 'und', 'van', 'von', 'la', 'le',
    'du', 'des', 'di', 'da', 'del', 'für', 'et', 'en'];

function titleCaseName(name) {
    const text = String(name === null || name === undefined ? '' : name);
    if (text !== text.toUpperCase()) return text;
    return text.split(' ').map((word, i) => {
        const lower = word.toLowerCase();
        if (NAME_SMALL_WORDS.includes(lower)) return i === 0 ? lower.charAt(0).toUpperCase() + lower.slice(1) : lower;
        if (word.length <= 3 || /\d/.test(word)) return word;
        return lower.replace(/(^|[^\p{L}\p{N}'’])(\p{L})/gu, (m, before, letter) => before + letter.toUpperCase());
    }).join(' ');
}
// filter-logic:end

// Tema: kayıtlı seçim uygulanır (index.html'deki küçük betik açık temayı sayfa çizilmeden uygular)
const savedTheme = localStorage.getItem('theme');
const startDark = savedTheme !== 'light';
document.body.classList.toggle('dark-mode', startDark);
moonIcon.classList.toggle('hidden', startDark);
sunIcon.classList.toggle('hidden', !startDark);
if (savedTheme === null) {
    localStorage.setItem('theme', 'dark');
}

const heartSVG = `<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"></path></svg>`;
const searchSVG = `<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>`;
const loadingSVG = `<svg class="spinner" xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="2" x2="12" y2="6"></line><line x1="12" y1="18" x2="12" y2="22"></line><line x1="4.93" y1="4.93" x2="7.76" y2="7.76"></line><line x1="16.24" y1="16.24" x2="19.07" y2="19.07"></line><line x1="2" y1="12" x2="6" y2="12"></line><line x1="18" y1="12" x2="22" y2="12"></line><line x1="4.93" y1="19.07" x2="7.76" y2="16.24"></line><line x1="16.24" y1="7.76" x2="19.07" y2="4.93"></line></svg>`;
const companySVG = `<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="2" width="16" height="20" rx="2" ry="2"></rect><path d="M9 22v-4h6v4"></path><path d="M8 6h.01"></path><path d="M16 6h.01"></path><path d="M12 6h.01"></path><path d="M12 10h.01"></path><path d="M12 14h.01"></path><path d="M16 10h.01"></path><path d="M16 14h.01"></path><path d="M8 10h.01"></path><path d="M8 14h.01"></path></svg>`;
const flagSVG = `<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"></path><line x1="4" y1="22" x2="4" y2="15"></line></svg>`;
const leftArrowSVG = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="19" y1="12" x2="5" y2="12"></line><polyline points="12 19 5 12 12 5"></polyline></svg>`;
const rightArrowSVG = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"></line><polyline points="12 5 19 12 12 19"></polyline></svg>`;
const pinSVG = `<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>`;
const calendarSVG = `<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>`;


// ==========================================
// FİLTRELER: arama, ülke ve alan (çoklu seçim), sonuç sayısı ve seçili filtreler
// ==========================================
// index.html'deki JSON bloklarını okur: filtre ayarları (filter-settings), eklenme günleri (added-dates)
function readPageData(id) {
    const block = document.getElementById(id);
    if (!block) return null;
    try {
        return JSON.parse(block.textContent);
    } catch (err) {
        console.error(`index.html'deki ${id} bloğu okunamadı:`, err);
        return null;
    }
}

const FILTER_SETTINGS = prepareFilterSettings(readPageData('filter-settings'));
const searchInput = document.getElementById('search-input');
const resultsCount = document.getElementById('results-count');
const activeFiltersBox = document.getElementById('active-filters');
const clearFiltersBtn = document.getElementById('clear-filters');

// false iken sayfada tablonun yerine 50 örnek satır var (ilk ziyarette tablo gelene kadar)
let dataReady = false;

const filterState = {
    location: { anchorId: 'location-anchor', listId: 'location-items', allText: 'All Locations', selected: new Set(), labels: new Map() },
    field: { anchorId: 'category-anchor', listId: 'category-items', allText: 'All Fields', selected: new Set(), labels: new Map() }
};

function formatCount(n) {
    return Number(n).toLocaleString('en-US');
}

function companiesText(n) {
    return `${formatCount(n)} ${n === 1 ? 'company' : 'companies'}`;
}

function updateSavedCount() {
    if (savedCount) savedCount.textContent = `(${savedJobs.length})`;
}

// Tablodan gelen satıra filtre ve arama için gereken bilgiler eklenir: alanları, ülkeleri, arama metni
function prepareJob(job) {
    job.company = job.company ? String(job.company) : '';
    job.name = job.name ? String(job.name) : titleCaseName(job.company);
    job.location = job.location ? String(job.location) : '';
    job.category = job.category ? String(job.category) : '';
    job.description = job.description ? String(job.description) : '';
    job.subcategory = Array.isArray(job.subcategory) ? job.subcategory : [];
    job.subcategory2 = Array.isArray(job.subcategory2) ? job.subcategory2 : [];
    const tags = job.subcategory.concat(job.subcategory2);
    const match = fieldMatch(job.category, tags, FILTER_SETTINGS);
    job.fields = match.fields;
    job.mainFields = match.direct.length ? match.direct : match.fields;
    job.countries = findCountries(job.location, FILTER_SETTINGS);
    const fieldNames = job.fields.map(slug => FILTER_SETTINGS.fieldNames.get(slug) || '');
    job.searchText = searchKey([job.company, job.location, job.category, tags.join(' | '), fieldNames.join(' | ')].join(' | '));
    job.descriptionWords = ' ' + searchKey(job.description).replace(/[^a-z0-9]+/g, ' ');
    return job;
}

function getSearchWords() {
    return searchKey(searchInput.value).split(/\s+/).filter(Boolean).map(word => ({
        text: word,
        inDescription: word.replace(/[^a-z0-9]+/g, ' ').trim()
    }));
}

// Aranan her kelime adda, konumda, kategoride, etiketlerde ya da açıklamada (kelime başında) geçmeli
function matchesSearch(job, words) {
    return words.every(word => job.searchText.includes(word.text) ||
        (word.inDescription !== '' && job.descriptionWords.includes(' ' + word.inDescription)));
}

function matchesFilters(job) {
    const countries = filterState.location.selected;
    if (countries.size && !job.countries.some(name => countries.has(name))) return false;
    const fields = filterState.field.selected;
    if (fields.size && !job.fields.some(slug => fields.has(slug))) return false;
    return true;
}

function filtersActive() {
    return searchInput.value.trim() !== '' || filterState.location.selected.size > 0 || filterState.field.selected.size > 0;
}

// Sitede listelenen şirketler: "tab" sütununda cold yazan satırlar. Tablodaki boş ya da yarım kalmış
// satırlar girmez. Üstteki sayı, listeler, filtreler ve Analytics hep bunları sayar (jobsData.length değil);
// /internships/ sayfaları da aynı kuralı kullanır (build_pages.py, parse_company()).
function listedCompanies() {
    return jobsData.filter(job => job.tab === 'cold');
}

// Açık sekmedeki şirketler (arama ve filtrelerden önce)
function jobsInTab() {
    if (currentTab === 'kaydedilenler') return jobsData.filter(job => savedJobs.includes(job.id));
    return listedCompanies();
}

// Ülke ve alan listeleri: sayılar tablodaki şirketlerden, şirketi olmayan seçenek gösterilmez
function rebuildFilterOptions() {
    const countryCounts = new Map();
    const fieldCounts = new Map();
    listedCompanies().forEach(job => {
        job.countries.forEach(name => countryCounts.set(name, (countryCounts.get(name) || 0) + 1));
        job.fields.forEach(slug => fieldCounts.set(slug, (fieldCounts.get(slug) || 0) + 1));
    });
    renderFilterOptions('location', FILTER_SETTINGS.countries.map(name => ({ value: name, label: name, count: countryCounts.get(name) || 0 })));
    renderFilterOptions('field', FILTER_SETTINGS.fields.map(f => ({ value: f.slug, label: f.name, count: fieldCounts.get(f.slug) || 0 })));
}

function renderFilterOptions(kind, options) {
    const state = filterState[kind];
    const list = document.getElementById(state.listId);
    const anchor = document.getElementById(state.anchorId);
    if (!list || !anchor) return;
    anchor.parentElement.classList.toggle('hidden', options.length === 0);
    state.labels = new Map(options.map(o => [o.value, o.label]));
    const focused = list.contains(document.activeElement) ? document.activeElement.value : null;
    const shown = options
        .filter(o => !dataReady || o.count > 0 || state.selected.has(o.value))
        .sort((a, b) => a.label.localeCompare(b.label, 'en'));
    let html = `<li><label><input type="checkbox" value="ALL"> <span class="loc-text">${escapeHTML(state.allText)}</span></label></li>`;
    shown.forEach(o => {
        const count = dataReady ? ` <span class="option-count">(${escapeHTML(formatCount(o.count))})</span>` : '';
        html += `<li><label><input type="checkbox" value="${escapeHTML(o.value)}"> <span class="loc-text">${escapeHTML(o.label)}</span>${count}</label></li>`;
    });
    list.innerHTML = html;
    syncFilterChecks(kind);
    updateFilterAnchor(kind);
    if (focused !== null) {
        const box = Array.from(list.querySelectorAll('input')).find(input => input.value === focused);
        if (box) box.focus();
    }
}

function syncFilterChecks(kind) {
    const state = filterState[kind];
    document.querySelectorAll(`#${state.listId} input[type="checkbox"]`).forEach(box => {
        box.checked = box.value === 'ALL' ? state.selected.size === 0 : state.selected.has(box.value);
    });
}

function updateFilterAnchor(kind) {
    const state = filterState[kind];
    const anchor = document.getElementById(state.anchorId);
    if (!anchor) return;
    const names = Array.from(state.selected, value => state.labels.get(value) || value);
    anchor.textContent = names.length ? names.join(', ') : state.allText;
}

function setDropdownOpen(wrapper, open) {
    wrapper.classList.toggle('visible', open);
    const anchor = wrapper.querySelector('.anchor');
    if (anchor) anchor.setAttribute('aria-expanded', open ? 'true' : 'false');
}

document.addEventListener('click', (e) => {
    document.querySelectorAll('.dropdown-check-list.visible').forEach(wrapper => {
        if (!wrapper.contains(e.target)) setDropdownOpen(wrapper, false);
    });
});

Object.keys(filterState).forEach(kind => {
    const state = filterState[kind];
    const anchor = document.getElementById(state.anchorId);
    const list = document.getElementById(state.listId);
    if (!anchor || !list) return;
    const wrapper = anchor.parentElement;

    anchor.addEventListener('click', () => {
        const open = !wrapper.classList.contains('visible');
        document.querySelectorAll('.dropdown-check-list.visible').forEach(other => setDropdownOpen(other, false));
        setDropdownOpen(wrapper, open);
    });

    list.addEventListener('change', (e) => {
        const box = e.target;
        if (!box || box.type !== 'checkbox') return;
        if (box.value === 'ALL') {
            state.selected.clear();
        } else if (box.checked) {
            state.selected.add(box.value);
        } else {
            state.selected.delete(box.value);
        }
        syncFilterChecks(kind);
        updateFilterAnchor(kind);
        renderJobs(true);
    });

    // Klavye: Esc listeyi kapatır ve odağı düğmeye geri verir; Tab ile listeden çıkınca liste kapanır
    wrapper.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && wrapper.classList.contains('visible')) {
            setDropdownOpen(wrapper, false);
            anchor.focus();
        }
    });
    wrapper.addEventListener('focusout', (e) => {
        if (e.relatedTarget && !wrapper.contains(e.relatedTarget)) setDropdownOpen(wrapper, false);
    });
});

// Filtrelerin altındaki satır: kaç şirket gösterildiği, seçili filtreler (× ile kaldırılır), "Clear filters"
function updateResultsBar(shownCount, tabCount) {
    if (!resultsCount) return;
    const active = filtersActive();
    let text;
    if (!dataReady && currentTab !== 'kaydedilenler') {
        text = 'Loading all companies…';
    } else if (currentTab === 'kaydedilenler') {
        text = active ? `${formatCount(shownCount)} of ${formatCount(tabCount)} saved companies`
            : `${formatCount(shownCount)} saved ${shownCount === 1 ? 'company' : 'companies'}`;
    } else if (currentTab === 'newly_added') {
        text = `${companiesText(shownCount)}, newest first`;
    } else {
        text = active ? `${formatCount(shownCount)} of ${companiesText(tabCount)}` : companiesText(tabCount);
    }
    resultsCount.textContent = text;
    renderActiveFilters();
}

function renderActiveFilters() {
    if (!activeFiltersBox) return;
    const chips = [];
    const query = searchInput.value.trim();
    if (query) chips.push({ kind: 'search', value: '', label: `“${query}”` });
    Object.keys(filterState).forEach(kind => {
        const state = filterState[kind];
        state.selected.forEach(value => chips.push({ kind: kind, value: value, label: state.labels.get(value) || value }));
    });
    activeFiltersBox.innerHTML = chips.map(chip => `<button type="button" class="filter-chip" data-kind="${escapeHTML(chip.kind)}" data-value="${escapeHTML(chip.value)}" aria-label="Remove filter ${escapeHTML(chip.label)}">${escapeHTML(chip.label)}<span class="filter-chip-x" aria-hidden="true">×</span></button>`).join('');
    if (clearFiltersBtn) clearFiltersBtn.classList.toggle('hidden', chips.length === 0);
}

if (activeFiltersBox) {
    activeFiltersBox.addEventListener('click', (e) => {
        const chip = e.target.closest('.filter-chip');
        if (!chip) return;
        const index = Array.from(activeFiltersBox.querySelectorAll('.filter-chip')).indexOf(chip);
        const kind = chip.getAttribute('data-kind');
        if (kind === 'search') {
            searchInput.value = '';
        } else if (filterState[kind]) {
            filterState[kind].selected.delete(chip.getAttribute('data-value'));
            syncFilterChecks(kind);
            updateFilterAnchor(kind);
        }
        renderJobs(true);
        const remaining = activeFiltersBox.querySelectorAll('.filter-chip');
        if (remaining.length) remaining[Math.min(index, remaining.length - 1)].focus();
    });
}

if (clearFiltersBtn) {
    clearFiltersBtn.addEventListener('click', () => {
        searchInput.value = '';
        Object.keys(filterState).forEach(kind => {
            filterState[kind].selected.clear();
            syncFilterChecks(kind);
            updateFilterAnchor(kind);
        });
        renderJobs(true);
    });
}

// Kartta en fazla 3 etiket: önce şirketin ana alanları (en fazla 2), sonra alt kategorileri
function cardTagsHTML(job) {
    const tags = [];
    const seen = new Set();
    const add = (label, className) => {
        const key = normKey(label);
        if (!key || seen.has(key) || tags.length >= 3) return;
        seen.add(key);
        tags.push(`<span class="${className}">${escapeHTML(label)}</span>`);
    };
    const mainNames = job.mainFields.map(slug => FILTER_SETTINGS.fieldNames.get(slug)).filter(Boolean);
    (mainNames.length ? mainNames : splitValues(job.category)).slice(0, 2).forEach(label => add(label, 'job-category'));
    job.subcategory.concat(job.subcategory2).forEach(label => add(label, 'job-subcategory-tag'));
    return tags.length ? `<div class="job-tags">${tags.join('')}</div>` : '';
}

// Şirketin siteye eklendiği gün (id -> "2026-12-22"), index.html'deki internerasmus-dates bloğundan.
// Ne zaman eklendiği bilinmeyen eski şirketler blokta yoktur.
const addedDays = new Map();
Object.entries(readPageData('added-dates') || {}).forEach(([day, ids]) => ids.forEach(id => addedDays.set(id, day)));

// "Recently Added" kartındaki tarih satırı; tarihi bilinmeyen şirkette boş
function addedDateHTML(job) {
    const day = addedDays.get(job.id);
    if (!day) return '';
    const text = new Date(day).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
    return `<div class="job-added">${calendarSVG}<span>Added <time datetime="${escapeHTML(day)}">${escapeHTML(text)}</time></span></div>`;
}

// Yeni veri gelince arama, seçili filtreler, yüklenen sayfa sayısı ve kaydırma yeri korunur
function setJobs(rows, ready) {
    jobsData = rows.map(row => prepareJob(Object.assign({}, row)));
    showJobs(ready);
}

function showJobs(ready) {
    dataReady = ready;
    rebuildFilterOptions();
    if (currentTab === 'analytics') {
        renderJobs(true);
    } else if (currentTab !== 'about' && currentTab !== 'recommendations') {
        refreshList();
    }
}

function refreshList() {
    const pages = currentPage;
    const scrollY = window.scrollY;
    const focusedCard = document.activeElement && document.activeElement.closest ? document.activeElement.closest('.job-card') : null;
    const focusedId = focusedCard ? focusedCard.getAttribute('data-id') : null;
    renderJobs(true);
    while (currentPage < pages && currentPage * itemsPerPage < currentFilteredJobs.length) {
        currentPage++;
        renderJobs(false);
    }
    window.scrollTo(0, scrollY);
    if (focusedId !== null) {
        const card = Array.from(jobContainer.querySelectorAll('.job-card')).find(c => c.getAttribute('data-id') === focusedId);
        if (card) card.focus({ preventScroll: true });
    }
}

// ==========================================
// 5. ADIM: ANİMASYON VE CACHE YÖNETİMİ
// ==========================================
let currentDisplayedCount = 50;
let fakeAnimationReqId = null;
let realAnimationReqId = null;
let isFakeAnimating = false;

function startFakeAnimation(start, fakeTarget, duration = 8000) {
    isFakeAnimating = true;
    let startTimestamp = null;

    const step = (timestamp) => {
        if (!isFakeAnimating) return; 
        if (!startTimestamp) startTimestamp = timestamp;
        const progress = Math.min((timestamp - startTimestamp) / duration, 1);
        
        const easeOut = 1 - Math.pow(1 - progress, 3);
        currentDisplayedCount = Math.floor(easeOut * (fakeTarget - start) + start);
        
        if (companiesCount) {
            companiesCount.innerHTML = `(${formatCount(currentDisplayedCount)}) <span style="display:inline-block; font-size:0.75rem; color:var(--accent-text); animation: spin 1s linear infinite;">⏳</span>`;
        }
        
        if (progress < 1) {
            fakeAnimationReqId = window.requestAnimationFrame(step);
        }
    };
    fakeAnimationReqId = window.requestAnimationFrame(step);
}

function finishAnimationToReal(realTarget) {
    isFakeAnimating = false;
    if (fakeAnimationReqId) {
        window.cancelAnimationFrame(fakeAnimationReqId);
        fakeAnimationReqId = null;
    }
    if (realAnimationReqId) {
        window.cancelAnimationFrame(realAnimationReqId);
    }

    let start = currentDisplayedCount;
    let duration = 1200; 
    let startTimestamp = null;

    const step = (timestamp) => {
        if (!startTimestamp) startTimestamp = timestamp;
        const progress = Math.min((timestamp - startTimestamp) / duration, 1);
        
        const easeOut = 1 - Math.pow(1 - progress, 3);
        currentDisplayedCount = Math.floor(easeOut * (realTarget - start) + start);
        
        if (companiesCount) {
            companiesCount.innerHTML = `(${formatCount(currentDisplayedCount)}) <span style="display:inline-block; font-size:0.75rem; color:var(--accent-text); animation: spin 1s linear infinite;">⏳</span>`;
        }
        
        if (progress < 1) {
            realAnimationReqId = window.requestAnimationFrame(step);
        } else {
            realAnimationReqId = null;
            currentDisplayedCount = realTarget;
            if (companiesCount) {
                companiesCount.textContent = `(${formatCount(realTarget)})`;
            }
        }
    };
    realAnimationReqId = window.requestAnimationFrame(step);
}

async function fetchJobs() {
    let cachedData = null;
    let parsedCache = null;

    try {
        cachedData = localStorage.getItem('cachedJobsData');
        if (cachedData) {
            parsedCache = JSON.parse(cachedData);
            if (!Array.isArray(parsedCache) || parsedCache.length < 50) {
                parsedCache = null; 
            }
        }
    } catch (e) {
        parsedCache = null;
    }

    if (parsedCache) {
        currentDisplayedCount = 50;
        setJobs(parsedCache, true);
        finishAnimationToReal(listedCompanies().length);
    } else {
        currentDisplayedCount = 50;
        startFakeAnimation(50, 1783, 8000); 
        setJobs(initialJobsData, false);

        if (jobsData.length === 0) {
            jobContainer.innerHTML = `
                <div class="empty-state">
                    ${loadingSVG}
                    <p>SYNCING DATABASE...</p>
                </div>
            `;
        }
    }

    try {
        const response = await fetch(SHEET_URL, { redirect: "follow" });
        const data = await response.json();
        
        if (!Array.isArray(data) || data.length === 0) throw new Error("Google Sheets'ten boş veri geldi.");

        const formattedData = data.map(job => {
            const name = displayName(job.company);
            return {
                id: parseInt(job.id),
                company: name.toUpperCase(),
                name: name,
                location: job.location ? toTitleCase(String(job.location)) : '',
                category: job.category ? String(job.category).toUpperCase() : '',
                subcategory: job.subcategory ? String(job.subcategory).toUpperCase().split(',').map(s => s.trim()).filter(s => s) : [],
                subcategory2: job.subcategory2 ? String(job.subcategory2).toUpperCase().split(',').map(s => s.trim()).filter(s => s) : [],
                tab: job.tab ? String(job.tab).trim().toLowerCase() : '',
                description: job.description ? toSentenceCase(String(job.description)) : '',
                requirements: job.requirements ? toSentenceCase(String(job.requirements)) : '',
                contact: (job.contacts || job.contact) ? String(job.contacts || job.contact) : '', 
                link: job.link || ''
            };
        });
        const freshData = JSON.stringify(formattedData);

        try {
            localStorage.setItem('cachedJobsData', freshData);
        } catch (storageError) {
            console.warn("Önbelleğe yazılamadı:", storageError);
        }

        // Tablo değiştiyse (ya da sayfada örnek satırlar varsa) liste yenilenir. Arama kutusundaki yazı,
        // seçili filtreler ve yüklenen sayfalar korunur, yani tablo gelmeden yazılan arama da uygulanır.
        const cachedCount = parsedCache ? listedCompanies().length : null;
        if (!parsedCache || freshData !== cachedData) {
            setJobs(formattedData, true);
        }

        const freshCount = listedCompanies().length;
        if (freshCount !== cachedCount) {
            finishAnimationToReal(freshCount);
        }
        
    } catch (error) {
        console.error("Veri çekme hatası:", error);
        if (jobsData.length === 0) {
            jobContainer.innerHTML = `
                <div class="empty-state">
                    <p style="color: #ef4444;">THE COMPANY LIST COULD NOT BE LOADED.<br>CHECK YOUR CONNECTION AND REFRESH THE PAGE.</p>
                </div>
            `;
        }
        if (!parsedCache) {
            finishAnimationToReal(listedCompanies().length);
            showJobs(true);
        }
    }
}


function renderJobs(resetPage = true) {
    if (currentTab === 'about' || currentTab === 'analytics' || currentTab === 'recommendations') {
        document.querySelector('.search-filter-section').classList.add('hidden');
        
        if (currentTab === 'about') {
            jobContainer.innerHTML = `
                <div style="grid-column: 1 / -1; max-width: 800px; margin: 2rem auto; padding: 3rem; background-color: var(--surface-color); border: 1px solid var(--border-color); border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.02);">
                    <h2 style="margin-bottom: 1.5rem; color: var(--text-main); font-size: 1.8rem; text-align: center;">ABOUT INTERNERASMUS</h2>
                    
                    <div style="margin-bottom: 2rem; background-color: rgba(239, 68, 68, 0.1); border-left: 4px solid #ef4444; padding: 1rem; border-radius: 0 4px 4px 0;">
                        <h4 style="color: #ef4444; margin-bottom: 0.5rem; font-size: 0.9rem;">DISCLAIMER</h4>
                        <p style="color: var(--text-main); font-size: 0.9rem; line-height: 1.6;">
                            THIS PROJECT IS AN INDEPENDENT, NON-PROFIT INITIATIVE. IT IS NOT AFFILIATED WITH, ENDORSED BY, OR CONNECTED TO THE EUROPEAN UNION OR THE OFFICIAL ERASMUS+ PROGRAMME IN ANY WAY.
                        </p>
                    </div>

                    <h3 style="color: var(--accent-text); font-size: 1.1rem; margin-bottom: 0.5rem;">WHAT IS THIS WEBSITE?</h3>
                    <p style="color: var(--text-muted); font-size: 1rem; line-height: 1.8; margin-bottom: 1.5rem;">
                        I initially built this website to help my friends and myself find Erasmus internships. Everyone I talked to had to contact 100+ companies, and only a few of them received replies. In the end, they found their internships by sending emails to a large number of companies.<br><br>
                        However, finding companies that match your criteria takes a lot of time. That's why I'm sharing my database of companies that I collected from university technology centers and companies participating in industry events. These sources indicate that the companies are active and more likely to offer internship opportunities.<br><br>
                        By filtering companies based on your criteria and using this website as an interactive, searchable spreadsheet, you can save a significant amount of time and find opportunities much more easily. You can also use it to search for full-time job opportunities, not just Erasmus internships.<br><br>
                        If you find this website useful, please consider sharing it so it can reach more people. I'd also love to hear your feedback to help improve it.<br><br>
                        This project is also open source. If you'd like to support it, please consider giving the GitHub repository a ⭐. It really helps the project gain visibility, motivates me to keep improving it, and makes it easier for others to discover.<br><br>
                        GitHub Repository: <a href="https://github.com/erentoklu/Erasmus-Internship-Companies" target="_blank" rel="noopener noreferrer" style="color: var(--accent-text); text-decoration: underline;">https://github.com/erentoklu/Erasmus-Internship-Companies</a><br><br>
                        Best of luck with your search!
                    </p>

                    <h3 style="color: var(--accent-text); font-size: 1.1rem; margin-bottom: 0.5rem; text-transform: uppercase;">YOUR DATA IS YOURS</h3>
                    <p style="color: var(--text-muted); font-size: 1rem; line-height: 1.8;">
                        No account creation is required. Every company you save is stored strictly on your own device's browser (localStorage). We do not track, store, or sell your personal data.
                    </p>
                </div>
            `;
        } else if (currentTab === 'recommendations') {
            jobContainer.innerHTML = `
                <div style="grid-column: 1 / -1; max-width: 600px; margin: 2rem auto; width: 100%;">
                    <div style="background-color: var(--surface-color); padding: 2.5rem; border: 1px solid var(--border-color); border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.02);">
                        <h2 style="color: var(--text-main); margin-bottom: 1rem; font-size: 1.8rem; text-align: center;">WE VALUE YOUR FEEDBACK</h2>
                        <p style="color: var(--text-muted); font-size: 0.95rem; margin-bottom: 2rem; text-align: center;">Do you want to suggest a new company, report a broken link, or share ideas to improve this platform? Send a message directly to the developer.</p>
                        <form id="recommendation-form" style="display: flex; flex-direction: column; gap: 1rem;">
                            <input type="hidden" name="form-name" value="feedback-form" />
                            <select id="topic-select" name="topic" class="filter-input custom-select" required style="width: 100%;">
                                <option value="" disabled selected>SELECT A TOPIC...</option>
                                <option value="SUGGEST_COMPANY">Suggest a New Company</option>
                                <option value="REPORT_ERROR">Report Broken Link / Error</option>
                                <option value="UX_SUGGESTION">Site Improvement Suggestion</option>
                                <option value="OTHER">Other</option>
                            </select>
                            <textarea name="message" class="filter-input" rows="6" placeholder="WRITE YOUR MESSAGE HERE..." required style="width: 100%; resize: vertical; font-family: inherit;"></textarea>
                            <button type="submit" class="copy-btn" style="margin-top: 0.5rem;">SEND FEEDBACK</button>
                        </form>
                    </div>
                </div>
            `;

            document.getElementById('recommendation-form').addEventListener('submit', submitFeedback);

            const topicSelect = document.getElementById('topic-select');
            if (topicSelect) {
                topicSelect.addEventListener('invalid', function() {
                    this.setCustomValidity('Please select an item in the list.');
                });
                topicSelect.addEventListener('input', function() {
                    this.setCustomValidity('');
                });
            }
        } else if (currentTab === 'analytics') {
            const companies = listedCompanies();
            const savedJobsData = jobsData.filter(job => savedJobs.includes(job.id));
            const savedCountTotal = savedJobsData.length;
            
            const getCountryCounts = (dataArray) => {
                const counts = {};
                dataArray.forEach(item => {
                    if (item.location && item.location.trim() !== '') {
                        const parts = item.location.split(',');
                        const country = parts[parts.length - 1].trim(); 
                        counts[country] = (counts[country] || 0) + 1;
                    }
                });
                return Object.entries(counts).sort((a, b) => b[1] - a[1]).slice(0, 10);
            };

            const getFixedCategoryCounts = (dataArray) => {
                const counts = { 'BUSINESS': 0, 'ENGINEERING': 0, 'SOFTWARE': 0, 'ART': 0 };
                dataArray.forEach(item => {
                    const combinedCats = [item.category, ...item.subcategory, ...item.subcategory2].join(' ').toUpperCase();
                    if (combinedCats.includes('BUSINESS') || combinedCats.includes('BUSSINESS')) counts['BUSINESS']++;
                    if (combinedCats.includes('ENGINEERING')) counts['ENGINEERING']++;
                    if (combinedCats.includes('SOFTWARE')) counts['SOFTWARE']++;
                    if (combinedCats.includes('ART')) counts['ART']++;
                });
                return Object.entries(counts).sort((a, b) => b[1] - a[1]);
            };

            const allLocData = getCountryCounts(companies);
            const allCatData = getFixedCategoryCounts(companies);
            const savedLocData = getCountryCounts(savedJobsData);
            const savedCatData = getFixedCategoryCounts(savedJobsData);

            jobContainer.innerHTML = `
                <div style="grid-column: 1 / -1; width: 100%; margin: 1rem auto; padding: 2rem; background-color: var(--surface-color); border: 1px solid var(--border-color); border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.02);">
                    <h2 style="margin-bottom: 2rem; color: var(--text-main); font-size: 1.8rem; text-align: center;">ANALYTICS IN NUMBERS</h2>
                    
                    <div style="display: flex; flex-wrap: wrap; gap: 2rem;">
                        <div style="flex: 1; min-width: 300px; background: var(--box-bg); padding: 1.5rem; border-radius: 8px; border: 1px solid var(--border-color);">
                            <h3 style="color: var(--accent-text); margin-bottom: 1.5rem; text-align: center; border-bottom: 1px solid var(--border-color); padding-bottom: 0.8rem;">ALL COMPANIES (${formatCount(companies.length)})</h3>
                            <div style="margin-bottom: 2.5rem;">
                                <h4 style="text-align: center; color: var(--text-main); font-size: 0.95rem; margin-bottom: 1rem; font-weight: 500;">COMPANIES BY COUNTRY</h4>
                                <canvas id="chart-all-loc"></canvas>
                            </div>
                            <div>
                                <h4 style="text-align: center; color: var(--text-main); font-size: 0.95rem; margin-bottom: 1rem; font-weight: 500;">COMPANIES BY CATEGORY</h4>
                                <canvas id="chart-all-cat"></canvas>
                            </div>
                        </div>

                        <div style="flex: 1; min-width: 300px; background: var(--box-bg); padding: 1.5rem; border-radius: 8px; border: 1px solid var(--border-color);">
                            <h3 style="color: #8e72be; margin-bottom: 1.5rem; text-align: center; border-bottom: 1px solid var(--border-color); padding-bottom: 0.8rem;">YOUR SAVED COMPANIES (${savedCountTotal})</h3>
                            ${savedCountTotal > 0 ? `
                                <div style="margin-bottom: 2.5rem;">
                                    <h4 style="text-align: center; color: var(--text-main); font-size: 0.95rem; margin-bottom: 1rem; font-weight: 500;">SAVED BY COUNTRY</h4>
                                    <canvas id="chart-saved-loc"></canvas>
                                </div>
                                <div>
                                    <h4 style="text-align: center; color: var(--text-main); font-size: 0.95rem; margin-bottom: 1rem; font-weight: 500;">SAVED BY CATEGORY</h4>
                                    <canvas id="chart-saved-cat"></canvas>
                                </div>
                            ` : `
                                <div style="display: flex; height: 80%; align-items: center; justify-content: center; color: var(--text-muted); font-style: italic;">
                                    YOU HAVEN'T SAVED ANY COMPANIES YET.
                                </div>
                            `}
                        </div>
                    </div>
                </div>
            `;

            const style = getComputedStyle(document.body);
            const colorAll = style.getPropertyValue('--accent-text').trim() || '#3730a3';
            const colorText = style.getPropertyValue('--text-main').trim() || '#0f172a';
            const colorGrid = style.getPropertyValue('--border-color').trim() || '#e2e8f0';
            
            const colorSavedBg = 'rgba(177, 156, 217, 0.9)';
            const colorSavedBorder = 'rgba(142, 114, 190, 1)';

            const renderChart = (canvasId, dataArray, barColorBg, barColorBorder = null) => {
                const ctx = document.getElementById(canvasId);
                if (!ctx) return;
                new Chart(ctx, {
                    type: 'bar',
                    data: {
                        labels: dataArray.map(item => item[0]),
                        datasets: [{
                            data: dataArray.map(item => item[1]),
                            backgroundColor: barColorBg,
                            borderColor: barColorBorder || barColorBg,
                            borderWidth: barColorBorder ? 1 : 0,
                            borderRadius: 4
                        }]
                    },
                    options: {
                        responsive: true,
                        plugins: { legend: { display: false } },
                        scales: {
                            y: { 
                                beginAtZero: true, 
                                ticks: { precision: 0, color: colorText },
                                grid: { color: colorGrid }
                            },
                            x: { 
                                ticks: { color: colorText },
                                grid: { display: false }
                            }
                        }
                    }
                });
            };

            setTimeout(() => {
                renderChart('chart-all-loc', allLocData, colorAll);
                renderChart('chart-all-cat', allCatData, colorAll);
                if (savedCountTotal > 0) {
                    renderChart('chart-saved-loc', savedLocData, colorSavedBg, colorSavedBorder);
                    renderChart('chart-saved-cat', savedCatData, colorSavedBg, colorSavedBorder);
                }
            }, 50);
        }
        return;
    }

    document.querySelector('.search-filter-section').classList.remove('hidden');

    if (resetPage) {
        jobContainer.innerHTML = '';
        currentPage = 1;
        updateSavedCount();

        if (currentTab === 'kaydedilenler') {
            const warningHTML = `
                <div class="local-storage-warning">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="flex-shrink: 0;"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
                    <span>NOTE: YOUR SAVED ITEMS ARE STORED LOCALLY ON THIS DEVICE. THEY WILL BE LOST IF YOU CLEAR YOUR BROWSER DATA OR ACCESS THE SITE FROM ANOTHER DEVICE.</span>
                </div>
            `;
            jobContainer.insertAdjacentHTML('beforeend', warningHTML);
        }

        const tabJobs = jobsInTab();
        const words = getSearchWords();
        currentFilteredJobs = tabJobs.filter(job => matchesSearch(job, words) && matchesFilters(job));

        if (currentTab === 'newly_added') {
            currentFilteredJobs.sort((a, b) => b.id - a.id);
            currentFilteredJobs = currentFilteredJobs.slice(0, 100);
        }

        updateResultsBar(currentFilteredJobs.length, tabJobs.length);

        if (currentFilteredJobs.length === 0) {
            const emptyMsg = currentTab === 'kaydedilenler' && tabJobs.length === 0 ? "YOU HAVEN'T SAVED ANY ITEMS YET." : "NO RECORDS FOUND MATCHING THESE CRITERIA.";
            jobContainer.insertAdjacentHTML('beforeend', `
                <div class="empty-state">
                    ${searchSVG}
                    <p>${emptyMsg}</p>
                </div>
            `);
            return;
        }
    }

    const startIndex = (currentPage - 1) * itemsPerPage;
    const endIndex = startIndex + itemsPerPage;
    const jobsToRender = currentFilteredJobs.slice(startIndex, endIndex);

    jobsToRender.forEach(job => {
        const isSaved = savedJobs.includes(job.id);

        const card = document.createElement('div');
        card.className = 'job-card';
        card.setAttribute('data-id', job.id);
        card.setAttribute('tabindex', '0'); 
        
        card.innerHTML = `
            <button class="save-btn ${isSaved ? 'saved' : ''}" aria-label="Save ${escapeHTML(job.name)}" aria-pressed="${isSaved ? 'true' : 'false'}">
                ${heartSVG}
            </button>
            <h3 class="job-title">
                ${companySVG}
                ${escapeHTML(job.company || 'UNKNOWN COMPANY')}
            </h3>
            <div class="job-location">${pinSVG}<span>${escapeHTML(job.location || 'LOCATION NOT SPECIFIED')}</span></div>
            ${currentTab === 'newly_added' ? addedDateHTML(job) : ''}
            ${job.description ? `<p class="job-description">${escapeHTML(job.description)}</p>` : ''}
            ${cardTagsHTML(job)}
        `;
        jobContainer.appendChild(card);
    });

    const oldLoadMoreBtn = document.getElementById('load-more-btn');
    if (oldLoadMoreBtn) {
        oldLoadMoreBtn.remove();
    }

    if (endIndex < currentFilteredJobs.length) {
        const loadMoreBtn = document.createElement('button');
        loadMoreBtn.id = 'load-more-btn';
        loadMoreBtn.textContent = `LOAD MORE (${formatCount(currentFilteredJobs.length - endIndex)} LEFT)`;
        loadMoreBtn.className = 'advanced-btn'; 
        loadMoreBtn.style.gridColumn = '1 / -1'; 
        loadMoreBtn.style.margin = '2rem auto';
        loadMoreBtn.style.display = 'block';
        loadMoreBtn.onclick = () => {
            currentPage++;
            renderJobs(false); 
        };
        jobContainer.appendChild(loadMoreBtn);
    }
}

jobContainer.addEventListener('click', (e) => {
    const card = e.target.closest('.job-card');
    if (!card) return;

    const jobId = parseInt(card.getAttribute('data-id'));
    const saveBtn = e.target.closest('.save-btn');

    if (saveBtn) {
        e.stopPropagation(); 
        if (savedJobs.includes(jobId)) {
            savedJobs = savedJobs.filter(id => id !== jobId);
            saveBtn.classList.remove('saved');
        } else {
            savedJobs.push(jobId);
            saveBtn.classList.add('saved');
        }
        saveBtn.setAttribute('aria-pressed', saveBtn.classList.contains('saved') ? 'true' : 'false');
        localStorage.setItem('savedJobs', JSON.stringify(savedJobs));
        updateSavedCount();
        
        if (currentTab === 'kaydedilenler' || currentTab === 'analytics') {
            renderJobs(true);
        }
    } else {
        openModal(jobId);
    }
});

function submitFeedback(event) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const submitBtn = form.querySelector('button[type="submit"]');
    
    submitBtn.textContent = "SENDING...";
    submitBtn.disabled = true;

    fetch("/", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams(formData).toString()
    })
    .then(response => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        form.innerHTML = `
            <div style='color: #10b981; font-weight: 600; text-align: center; padding: 2rem; border: 1px dashed #10b981; border-radius: 6px;'>
                ✓ THANK YOU!
                <br>
                <span style='color: var(--text-muted); font-size: 0.9rem; font-weight: 400;'>Your message has been sent successfully.</span>
            </div>
        `;
    })
    .catch(error => {
        console.error("Error:", error);
        submitBtn.textContent = "ERROR. TRY AGAIN";
        submitBtn.disabled = false;
    });
}

// Soğuk mail şablonları: konu satırı ve metin ayrı (metne "Subject:" satırı karışmaz). Şirket adı
// tablodaki yazılışıyla, sondaki GmbH, B.V. gibi şirket türü olmadan gelir.
function mailTemplates(company) {
    return {
        standard: { subject: 'Inquiry Regarding Erasmus+ Internship Opportunities - [Your Name]', body: `Dear Hiring Team at ${company},\n\nI hope this email finds you well. \nI am currently studying [Your Major] at [Your University] in [Your Country], and I have been following the impressive work your team is doing. \n\nI am reaching out to inquire about the possibility of joining ${company} for an Erasmus+ internship. I am eligible for an Erasmus+ grant, which will fully support my stay.\n\nPlease find my CV attached. I would be thrilled to discuss how my background could contribute to your projects.\n\nBest regards,\n[Your Name]` },
        casual: { subject: 'Reaching out for an Erasmus+ Internship - [Your Name]', body: `Hi ${company} Team,\n\nI've been following your recent projects and I really love the direction you're heading! I'm a [Your Major] student at [Your University] and I'm looking for a team where I can contribute and learn as part of an Erasmus+ internship.\n\nI have full grant coverage from the Erasmus program, meaning my stay is completely funded. I'd love to chat about how I could help out your team during my internship.\n\nI've attached my CV for your review. Let me know if you'd be open to a quick call!\n\nBest,\n[Your Name]` },
        technical: { subject: 'Technical Erasmus+ Internship Inquiry - [Your Name]', body: `Dear Hiring Manager,\n\nI am a [Your Major] student with a strong background in [Skill 1] and [Skill 2]. I have been closely following ${company}'s work, particularly regarding [Specific Project/Technology], and I am very interested in contributing to your engineering team.\n\nI am planning an Erasmus+ internship and have secured full funding. My previous experience includes [Briefly mention a project or technical achievement], which aligns closely with your current technical focus.\n\nPlease find my CV and portfolio attached. I would appreciate the opportunity to discuss how my technical skills can bring value to ${company}.\n\nSincerely,\n[Your Name]` },
        enthusiastic: { subject: `Highly Driven [Your Major] Student Eager to Join ${company} - Erasmus+`, body: `Dear ${company} Team,\n\nI am an absolute fan of the innovative work you do! As a [Your Major] student at [Your University], joining your team has been a significant goal of mine. I am reaching out to see if you would be open to hosting a passionate and dedicated intern under the Erasmus+ program.\n\nSince I am fully supported by the Erasmus+ grant, there would be no financial burden on the company. I am highly motivated, a fast learner, and absolutely ready to give my 100% to your upcoming projects. \n\nI have attached my CV and would be incredibly grateful for the chance to speak with you. Thank you for your time and inspiring work!\n\nWarm regards,\n[Your Name]` }
    };
}

function bindCopyButton(id, getText, label) {
    const button = document.getElementById(id);
    if (!button) return;
    button.addEventListener('click', () => {
        navigator.clipboard.writeText(getText()).then(() => {
            button.textContent = 'COPIED! ✓';
            button.classList.add('success');
            setTimeout(() => {
                button.textContent = label;
                button.classList.remove('success');
            }, 2000);
        });
    });
}

function openModal(jobId) {
    currentOpenJobId = jobId; 
    const job = jobsData.find(j => j.id === jobId);
    if (!job) return;

    const allSubs = [...job.subcategory, ...job.subcategory2];
    const subCategoriesText = allSubs.length > 0 ? allSubs.join(', ') : (job.category || 'GENERAL');

    let contactHTML = '';
    if (job.contact && job.contact.trim() !== '') {
        contactHTML = `
            <div class="modal-section" style="margin-bottom: 1.5rem; padding: 1rem; background-color: var(--box-bg); border: 1px solid var(--border-color); border-radius: 6px;">
                <h4 style="color: var(--accent-text); margin-bottom: 0.5rem; display: flex; align-items: center; gap: 0.5rem;">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"></path></svg>
                    CONTACT INFO
                </h4>
                <p style="font-family: monospace; font-size: 0.95rem;">${escapeHTML(job.contact)}</p>
            </div>
        `;
    }

    let contentHTML = `
        <h2 class="modal-title">
            ${companySVG}
            ${escapeHTML(job.company)}
        </h2>
        <div class="modal-company">${escapeHTML(subCategoriesText)} — ${escapeHTML(job.location)}</div>
        
        <div class="modal-section">
            <h4>DESCRIPTION</h4>
            <p>${escapeHTML(job.description || 'No description provided.')}</p>
        </div>
        <div class="modal-section">
            <h4>REQUIREMENTS & DETAILS</h4>
            <p>${escapeHTML(job.requirements || 'Not specified.')}</p>
        </div>
        
        ${contactHTML}
    `;

    const templates = job.tab === 'cold' ? mailTemplates(job.name || job.company) : null;
    if (templates) {
        contentHTML += `
            <div class="modal-section">
                <h4>COLD MAIL TEMPLATES</h4>
                <select id="template-selector" class="filter-input custom-select" aria-label="Email template style" style="margin-bottom: 1rem; width: 100%;">
                    <option value="standard">Standard / Professional</option>
                    <option value="casual">Casual Corporate</option>
                    <option value="technical">Technical Focus</option>
                    <option value="enthusiastic">Highly Enthusiastic</option>
                </select>
                <div class="mail-subject-row">
                    <span class="mail-subject-label">Subject</span>
                    <span class="mail-subject-text" id="mail-subject">${escapeHTML(templates.standard.subject)}</span>
                    <button type="button" class="copy-subject-btn" id="copy-subject-btn">COPY SUBJECT</button>
                </div>
                <div class="mail-template-box" id="mail-text">${escapeHTML(templates.standard.body)}</div>
                <button class="copy-btn" id="copy-btn" style="margin-bottom: 1rem;">COPY EMAIL TEXT</button>
            </div>
        `;
    }

    if (job.link && job.link.trim() !== "") {
        const websiteLink = safeLink(job.link);
        contentHTML += `
            <div class="modal-section" style="margin-top: 1.5rem; text-align: center;">
                ${websiteLink ? `<a href="${escapeHTML(websiteLink)}" target="_blank" rel="noopener noreferrer" class="copy-btn" style="display: block; text-decoration: none; background-color: var(--text-main);">
                    GO TO WEBSITE
                </a>` : ''}
                <div style="font-size: 0.75rem; color: var(--text-muted); margin-top: 8px; word-break: break-all;">
                    🔗 ${escapeHTML(job.link)}
                </div>
            </div>
        `;
    }

    contentHTML += `
        <div class="modal-nav-hint">
            <button class="modal-nav-btn" data-step="-1" aria-label="Previous">
                ${leftArrowSVG} <span class="nav-text"><kbd>A</kbd> / <kbd>←</kbd> PREV</span>
            </button>
            <button id="modal-report-btn" class="report-btn" data-company="${escapeHTML(job.company)}" data-id="${escapeHTML(job.id)}" aria-label="Report an issue">
                ${flagSVG} REPORT
            </button>
            <button class="modal-nav-btn" data-step="1" aria-label="Next">
                <span class="nav-text">NEXT <kbd>→</kbd> / <kbd>D</kbd></span> ${rightArrowSVG}
            </button>
        </div>
    `;

    modalBody.innerHTML = contentHTML;
    modal.classList.remove('hidden');
    document.body.style.overflow = 'hidden'; 
    document.querySelector('.modal-content').scrollTop = 0; 

    const modalReportBtn = document.getElementById('modal-report-btn');
    if (modalReportBtn) {
        modalReportBtn.addEventListener('click', (e) => {
            modalReportBtn.innerHTML = '✓ THANKS!';
            modalReportBtn.classList.add('success-state');
            modalReportBtn.disabled = true;
            modalReportBtn.style.cursor = 'default';

            const companyName = modalReportBtn.getAttribute('data-company');
            const clickedJobId = modalReportBtn.getAttribute('data-id');

            const formData = new URLSearchParams();
            formData.append("form-name", "feedback-form");
            formData.append("topic", "REPORT_ERROR");
            formData.append("company_name", companyName);
            formData.append("company_id", clickedJobId);
            formData.append("message", `Kullanıcı "${companyName}" (ID: #${clickedJobId}) adlı şirket için hata bildiriminde bulundu.`);

            fetch("/", {
                method: "POST",
                headers: { "Content-Type": "application/x-www-form-urlencoded" },
                body: formData.toString()
            }).catch(err => console.error("Rapor gönderilemedi:", err));
        });
    }

    if (templates) {
        let chosen = templates.standard;
        const templateSelector = document.getElementById('template-selector');
        const mailSubject = document.getElementById('mail-subject');
        const mailText = document.getElementById('mail-text');
        templateSelector.addEventListener('change', (e) => {
            chosen = templates[e.target.value] || templates.standard;
            mailSubject.textContent = chosen.subject;
            mailText.textContent = chosen.body;
        });
        bindCopyButton('copy-subject-btn', () => chosen.subject, 'COPY SUBJECT');
        bindCopyButton('copy-btn', () => chosen.body, 'COPY EMAIL TEXT');
    }
}

function navigateModal(direction) {
    if (currentFilteredJobs.length === 0) return;
    const currentIndex = currentFilteredJobs.findIndex(job => job.id === currentOpenJobId);
    if (currentIndex === -1) return;

    let newIndex = currentIndex + direction;
    
    if (newIndex >= currentFilteredJobs.length) {
        newIndex = 0;
    } else if (newIndex < 0) {
        newIndex = currentFilteredJobs.length - 1;
    }

    openModal(currentFilteredJobs[newIndex].id);
}

function closeModal() {
    modal.classList.add('hidden');
    document.body.style.overflow = 'auto';
    currentOpenJobId = null; 
}

closeModalBtn.addEventListener('click', closeModal);
modalOverlay.addEventListener('click', closeModal);
modalBody.addEventListener('click', (e) => {
    const navButton = e.target.closest('.modal-nav-btn');
    if (navButton) navigateModal(Number(navButton.dataset.step));
});

tabButtons.forEach(button => {
    button.addEventListener('click', () => {
        tabButtons.forEach(btn => btn.classList.remove('active'));
        button.classList.add('active');
        currentTab = button.getAttribute('data-tab');
        renderJobs(true);
    });
});

themeToggle.addEventListener('click', () => {
    document.body.classList.toggle('dark-mode');
    moonIcon.classList.toggle('hidden');
    sunIcon.classList.toggle('hidden');
    
    if (document.body.classList.contains('dark-mode')) {
        localStorage.setItem('theme', 'dark');
    } else {
        localStorage.setItem('theme', 'light');
    }

    if (currentTab === 'analytics') {
        renderJobs(true);
    }
});

jobContainer.addEventListener('keydown', (e) => {
    if (e.target.id === 'load-more-btn') {
        if (e.key === 'ArrowUp' || e.key.toLowerCase() === 'w' || e.key === 'ArrowLeft' || e.key.toLowerCase() === 'a') {
            e.preventDefault();
            const cards = Array.from(jobContainer.querySelectorAll('.job-card'));
            if (cards.length > 0) {
                cards[cards.length - 1].focus(); 
            }
        }
        return; 
    }

    const card = e.target.closest('.job-card');
    if (!card) return;
    if (e.target.closest('.save-btn')) return; // kalp düğmesi: Enter/boşluk kaydeder, kartı açmaz

    if (e.key === 'Enter') {
        e.preventDefault();
        card.click();
        return;
    }

    const cards = Array.from(jobContainer.querySelectorAll('.job-card'));
    const index = cards.indexOf(card);
    if (index === -1) return;

    const gridStyle = window.getComputedStyle(jobContainer);
    const columns = gridStyle.gridTemplateColumns.trim().split(/\s+/).length;
    let nextIndex = null;

    if (e.key === 'ArrowRight' || e.key.toLowerCase() === 'd') {
        nextIndex = index + 1;
    } else if (e.key === 'ArrowLeft' || e.key.toLowerCase() === 'a') {
        nextIndex = index - 1;
    } else if (e.key === 'ArrowDown' || e.key.toLowerCase() === 's') {
        nextIndex = index + columns;
        
        if (nextIndex >= cards.length) {
            const loadMoreBtn = document.getElementById('load-more-btn');
            if (loadMoreBtn) {
                e.preventDefault();
                loadMoreBtn.focus();
                return;
            }
        }
    } else if (e.key === 'ArrowUp' || e.key.toLowerCase() === 'w') {
        nextIndex = index - columns;
    }

    if (nextIndex !== null && nextIndex >= 0 && nextIndex < cards.length) {
        e.preventDefault(); 
        cards[nextIndex].focus();
    }
});

document.addEventListener('keydown', (e) => {
    if (!modal.classList.contains('hidden') && currentOpenJobId !== null) {
        if (e.key === 'Escape') {
            closeModal();
        } else if (e.key === 'ArrowRight' || e.key.toLowerCase() === 'd') {
            navigateModal(1);
        } else if (e.key === 'ArrowLeft' || e.key.toLowerCase() === 'a') {
            navigateModal(-1);
        }
    }
});

const logoLink = document.getElementById('logo-link');
if (logoLink) {
    logoLink.addEventListener('click', () => {
        const coldTab = document.querySelector('.tab-btn[data-tab="cold"]');
        if (coldTab && currentTab !== 'cold') {
            coldTab.click();
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }
    });
}

searchInput.addEventListener('input', () => renderJobs(true));

fetchJobs();