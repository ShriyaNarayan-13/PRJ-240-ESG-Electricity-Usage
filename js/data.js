/**
 * PRJ 240: ESG Campus Electricity Monitoring System
 * Mock / Sample Telemetry Dataset
 * 
 * Note for Reviewer: In the final production system, this data layer
 * will be replaced by real-time IoT smart meter telemetry from college sub-stations.
 */

const CAMPUS_DATA = {
    // Consolidated Campus
    all: {
        name: "Entire Campus",
        totalMonthlyKwh: 48250,
        dailyAvgKwh: 1608,
        costPerKwh: 8.0, // standard institutional tariff in INR
        carbonFactor: 0.82, // approx 0.82 kg CO2 per kWh grid average
        dailyHourly: [
            { time: "00:00", kwh: 28 },
            { time: "02:00", kwh: 22 },
            { time: "04:00", kwh: 20 },
            { time: "06:00", kwh: 35 },
            { time: "08:00", kwh: 85 },
            { time: "10:00", kwh: 165 }, // Morning classes & lab start
            { time: "12:00", kwh: 190 }, // Peak academic load
            { time: "14:00", kwh: 180 }, // Afternoon session
            { time: "16:00", kwh: 155 },
            { time: "18:00", kwh: 110 }, // Evening library & campus lighting
            { time: "20:00", kwh: 85 },  // Hostel study hours
            { time: "22:00", kwh: 55 }
        ],
        monthlyHistory: [
            { month: "Jan", kwh: 36000 },
            { month: "Feb", kwh: 38500 },
            { month: "Mar", kwh: 44200 },
            { month: "Apr", kwh: 52100 }, // Summer heat begins (HVAC/fans)
            { month: "May", kwh: 56400 }, // Peak summer exams
            { month: "Jun", kwh: 28000 }, // Semester vacation (low load)
            { month: "Jul", kwh: 32000 }, // Reopening
            { month: "Aug", kwh: 45000 },
            { month: "Sep", kwh: 48250 }, // Current month
            { month: "Oct", kwh: 46800 },
            { month: "Nov", kwh: 42000 },
            { month: "Dec", kwh: 37500 }
        ]
    },

    // Academic Block A & B
    academic: {
        name: "Academic Block A & B",
        totalMonthlyKwh: 12500,
        dailyAvgKwh: 416,
        costPerKwh: 8.0,
        carbonFactor: 0.82,
        dailyHourly: [
            { time: "00:00", kwh: 2 },
            { time: "02:00", kwh: 2 },
            { time: "04:00", kwh: 3 },
            { time: "06:00", kwh: 8 },
            { time: "08:00", kwh: 32 },
            { time: "10:00", kwh: 62 },
            { time: "12:00", kwh: 70 },
            { time: "14:00", kwh: 65 },
            { time: "16:00", kwh: 50 },
            { time: "18:00", kwh: 15 },
            { time: "20:00", kwh: 5 },
            { time: "22:00", kwh: 3 }
        ],
        monthlyHistory: [
            { month: "Jan", kwh: 9200 },
            { month: "Feb", kwh: 9800 },
            { month: "Mar", kwh: 11500 },
            { month: "Apr", kwh: 13800 },
            { month: "May", kwh: 14500 },
            { month: "Jun", kwh: 6000 },
            { month: "Jul", kwh: 7500 },
            { month: "Aug", kwh: 11800 },
            { month: "Sep", kwh: 12500 },
            { month: "Oct", kwh: 12100 },
            { month: "Nov", kwh: 11000 },
            { month: "Dec", kwh: 9500 }
        ]
    },

    // Science & Computer Labs (High equipment consumption)
    labs: {
        name: "Science & Computer Labs",
        totalMonthlyKwh: 16800,
        dailyAvgKwh: 560,
        costPerKwh: 8.0,
        carbonFactor: 0.82,
        dailyHourly: [
            { time: "00:00", kwh: 10 }, // Server room base load
            { time: "02:00", kwh: 10 },
            { time: "04:00", kwh: 10 },
            { time: "06:00", kwh: 12 },
            { time: "08:00", kwh: 35 },
            { time: "10:00", kwh: 68 },
            { time: "12:00", kwh: 82 },
            { time: "14:00", kwh: 78 },
            { time: "16:00", kwh: 64 },
            { time: "18:00", kwh: 28 },
            { time: "20:00", kwh: 18 },
            { time: "22:00", kwh: 12 }
        ],
        monthlyHistory: [
            { month: "Jan", kwh: 13200 },
            { month: "Feb", kwh: 14000 },
            { month: "Mar", kwh: 15600 },
            { month: "Apr", kwh: 17800 },
            { month: "May", kwh: 18500 },
            { month: "Jun", kwh: 11000 },
            { month: "Jul", kwh: 12500 },
            { month: "Aug", kwh: 16000 },
            { month: "Sep", kwh: 16800 },
            { month: "Oct", kwh: 16200 },
            { month: "Nov", kwh: 15000 },
            { month: "Dec", kwh: 13800 }
        ]
    },

    // Central Library
    library: {
        name: "Central Library",
        totalMonthlyKwh: 4200,
        dailyAvgKwh: 140,
        costPerKwh: 8.0,
        carbonFactor: 0.82,
        dailyHourly: [
            { time: "00:00", kwh: 1 },
            { time: "02:00", kwh: 1 },
            { time: "04:00", kwh: 1 },
            { time: "06:00", kwh: 2 },
            { time: "08:00", kwh: 12 },
            { time: "10:00", kwh: 18 },
            { time: "12:00", kwh: 22 },
            { time: "14:00", kwh: 21 },
            { time: "16:00", kwh: 20 },
            { time: "18:00", kwh: 24 }, // Evening peak study
            { time: "20:00", kwh: 22 },
            { time: "22:00", kwh: 8 }
        ],
        monthlyHistory: [
            { month: "Jan", kwh: 3400 },
            { month: "Feb", kwh: 3600 },
            { month: "Mar", kwh: 4000 },
            { month: "Apr", kwh: 4500 },
            { month: "May", kwh: 4800 },
            { month: "Jun", kwh: 2200 },
            { month: "Jul", kwh: 2800 },
            { month: "Aug", kwh: 3900 },
            { month: "Sep", kwh: 4200 },
            { month: "Oct", kwh: 4100 },
            { month: "Nov", kwh: 3800 },
            { month: "Dec", kwh: 3500 }
        ]
    },

    // Student Hostels (Morning & Night high usage)
    hostel: {
        name: "Student Hostels",
        totalMonthlyKwh: 11250,
        dailyAvgKwh: 375,
        costPerKwh: 8.0,
        carbonFactor: 0.82,
        dailyHourly: [
            { time: "00:00", kwh: 12 },
            { time: "02:00", kwh: 7 },
            { time: "04:00", kwh: 5 },
            { time: "06:00", kwh: 12 },
            { time: "08:00", kwh: 18 },
            { time: "10:00", kwh: 8 },  // Empty during lectures
            { time: "12:00", kwh: 6 },
            { time: "14:00", kwh: 6 },
            { time: "16:00", kwh: 10 },
            { time: "18:00", kwh: 32 }, // Return from classes
            { time: "20:00", kwh: 42 }, // Dinner & studies
            { time: "22:00", kwh: 30 }
        ],
        monthlyHistory: [
            { month: "Jan", kwh: 8100 },
            { month: "Feb", kwh: 8800 },
            { month: "Mar", kwh: 10200 },
            { month: "Apr", kwh: 12500 },
            { month: "May", kwh: 13800 },
            { month: "Jun", kwh: 4000 },
            { month: "Jul", kwh: 6000 },
            { month: "Aug", kwh: 10500 },
            { month: "Sep", kwh: 11250 },
            { month: "Oct", kwh: 10800 },
            { month: "Nov", kwh: 9800 },
            { month: "Dec", kwh: 8500 }
        ]
    },

    // Admin & Auditorium
    admin: {
        name: "Admin & Auditorium",
        totalMonthlyKwh: 3500,
        dailyAvgKwh: 116,
        costPerKwh: 8.0,
        carbonFactor: 0.82,
        dailyHourly: [
            { time: "00:00", kwh: 3 },
            { time: "02:00", kwh: 2 },
            { time: "04:00", kwh: 1 },
            { time: "06:00", kwh: 1 },
            { time: "08:00", kwh: 8 },
            { time: "10:00", kwh: 17 },
            { time: "12:00", kwh: 18 },
            { time: "14:00", kwh: 18 },
            { time: "16:00", kwh: 12 },
            { time: "18:00", kwh: 4 },
            { time: "20:00", kwh: 2 },
            { time: "22:00", kwh: 2 }
        ],
        monthlyHistory: [
            { month: "Jan", kwh: 2100 },
            { month: "Feb", kwh: 2300 },
            { month: "Mar", kwh: 2900 },
            { month: "Apr", kwh: 3500 },
            { month: "May", kwh: 3800 },
            { month: "Jun", kwh: 1800 },
            { month: "Jul", kwh: 2000 },
            { month: "Aug", kwh: 3100 },
            { month: "Sep", kwh: 3500 },
            { month: "Oct", kwh: 3400 },
            { month: "Nov", kwh: 3100 },
            { month: "Dec", kwh: 2700 }
        ]
    }
};

// Distribution of electricity by zone for the whole campus
const ZONE_DISTRIBUTION = [
    { name: "Science & Computer Labs", percentage: 35, color: "#10b981", kwh: "16,800 kWh" },
    { name: "Academic Blocks A & B", percentage: 26, color: "#0284c7", kwh: "12,500 kWh" },
    { name: "Student Hostels", percentage: 23, color: "#f59e0b", kwh: "11,250 kWh" },
    { name: "Central Library", percentage: 9, color: "#8b5cf6", kwh: "4,200 kWh" },
    { name: "Admin & Auditorium", percentage: 7, color: "#64748b", kwh: "3,500 kWh" }
];

// Curated Energy Saving Suggestions mapped directly to the ESG Framework
const ESG_SUGGESTIONS = [
    {
        id: "sug-1",
        title: "Smart Lab Equipment & PC Idle-Shutdown",
        category: "Technological Intervention",
        icon: "💻",
        description: "Install automated shutdown scripts on 350+ laboratory computers and enforce master switches on testing benches post 5:00 PM.",
        savings: "Estimated 6.5% (~3,100 kWh/mo)",
        impact: "High Impact"
    },
    {
        id: "sug-2",
        title: "HVAC Temperature Calibration (24°C Standard)",
        category: "Operational Governance",
        icon: "❄️",
        description: "Calibrate AC thermostats in seminar halls and staff rooms to standard 24°C instead of 18°C. Each 1°C increase saves ~6% AC power.",
        savings: "Estimated 4.2% (~2,000 kWh/mo)",
        impact: "High Impact"
    },
    {
        id: "sug-3",
        title: "Occupancy Sensors in Corridors & Restrooms",
        category: "Infrastructure Retrofit",
        icon: "💡",
        description: "Deploy PIR motion detection switches in low-traffic corridors of Academic Block B and restrooms to eliminate overnight light waste.",
        savings: "Estimated 2.8% (~1,350 kWh/mo)",
        impact: "Medium Impact"
    },
    {
        id: "sug-4",
        title: "Solar Rooftop Net-Metering Feasibility",
        category: "Renewable Energy (E-Pillar)",
        icon: "☀️",
        description: "Feasibility proposal for 50 kWp rooftop solar PV on Central Library roof to generate clean baseline power during peak academic daylight hours.",
        savings: "Estimated 18.0% Clean Offset",
        impact: "Long-term ESG"
    }
];
