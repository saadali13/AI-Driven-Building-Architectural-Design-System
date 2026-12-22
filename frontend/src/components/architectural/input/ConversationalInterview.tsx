import React, { useState, useEffect } from 'react';
import {
  MessageSquare,
  ArrowRight,
  ArrowLeft,
  RotateCcw,
  Sparkles,
  CheckCircle2,
  Bookmark,
  Check,
  ChevronRight,
  Building,
  Compass,
  Layers,
  HelpCircle,
  Save,
} from 'lucide-react';
import {
  ArchitecturalPromptSections,
  PromptConflictAlert,
  ArchitecturalStyle,
  InterviewQuestionItem,
  InterviewSessionData,
} from '../../../types';

interface Props {
  onCompleteInterview: (data: {
    rawAnswers: Record<string, string>;
    sections: ArchitecturalPromptSections;
    compiledText: string;
    conflicts: PromptConflictAlert[];
  }) => void;
  onBackToModeSelect?: () => void;
}

const STORAGE_KEY_INTERVIEW = 'archicraft_active_interview_session';

export const INTERVIEW_QUESTIONS: InterviewQuestionItem[] = [
  {
    id: 'q_plot_size',
    category: 'plot',
    question: 'What is the plot size and dimensions of your land?',
    whyExplanation: 'Plot dimensions determine mandatory bylaw setbacks (CDA/LDA) and maximum permissible ground covered area.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: '5 Marla (25 × 45 ft)', value: '25x45 ft (5 Marla)', description: 'Standard compact residential plot (1,125 sq.ft)' },
      { label: '7 Marla (30 × 52.5 ft)', value: '30x52.5 ft (7 Marla)', description: 'Popular family plot size (1,575 sq.ft)' },
      { label: '10 Marla (35 × 65 ft)', value: '35x65 ft (10 Marla)', description: 'Prime suburban residence (2,275 sq.ft)' },
      { label: '1 Kanal (50 × 90 ft)', value: '50x90 ft (1 Kanal)', description: 'Spacious luxury estate plot (4,500 sq.ft)' },
      { label: 'Custom Plot Dimensions', value: 'custom', description: 'Enter exact frontage and depth in feet' },
    ],
    placeholder: 'e.g. 35 ft width by 65 ft length',
  },
  {
    id: 'q_city_society',
    category: 'plot',
    question: 'In which city and housing development is this plot situated?',
    whyExplanation: 'Building bylaws differ: CDA Islamabad requires 7.5ft front setbacks, LDA Lahore enforces 5ft, and DHA regulates height covenants.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: 'Islamabad (CDA / DHA / Bahria)', value: 'Islamabad (CDA/DHA)', description: 'CDA 2020 Building Regulations' },
      { label: 'Lahore (LDA / DHA / Bahria)', value: 'Lahore (LDA/DHA)', description: 'LDA Building Bylaws 2019' },
      { label: 'Rawalpindi (RDA / Bahria / DHA)', value: 'Rawalpindi (RDA)', description: 'RDA Building Standards' },
      { label: 'Karachi (SBCA / DHA / Bahria)', value: 'Karachi (SBCA/DHA)', description: 'SBCA Compulsory Open Spaces' },
      { label: 'Peshawar / Multan / Faisalabad', value: 'Other Pakistani City', description: 'Provincial municipal bylaws' },
    ],
    placeholder: 'e.g. DHA Phase 2, Islamabad',
  },
  {
    id: 'q_plot_orientation',
    category: 'plot',
    question: 'What is the orientation and road access of your plot?',
    whyExplanation: 'Plot orientation dictates solar heat gain, window glazing positions, and prevailing breeze direction.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: 'North Facing (Direct Front)', value: 'North Facing', description: 'Ideal diffuse daylight; minimal harsh summer afternoon sun' },
      { label: 'South Facing (High Sunshine)', value: 'South Facing', description: 'Ample winter sun; requires shading cantilevers' },
      { label: 'West Facing (Evening Sun)', value: 'West Facing', description: 'Requires thermal wall buffers or louvers' },
      { label: 'East Facing (Morning Sun)', value: 'East Facing', description: 'Gentle sunrise lighting in drawing/porch' },
      { label: 'Corner Plot (Dual Road Access)', value: 'Corner Plot (Dual Access)', description: 'Front and side road clearance with 2 entries' },
    ],
  },
  {
    id: 'q_floors',
    category: 'building',
    question: 'How many building floors / storeys are you planning to construct?',
    whyExplanation: 'Storey count determines vertical circulation staircases, bedroom distribution, and foundation load design.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: 'Ground Floor Only (Single Storey)', value: 'Single Storey (1 Floor)', description: 'All living spaces, master beds, and lawn on ground level' },
      { label: 'Ground + 1st Floor (Double Storey)', value: 'Double Storey (2 Floors)', description: 'Standard Pakistani format: formal ground + family first' },
      { label: 'Ground + 1st + 2nd (Triple Storey)', value: 'Triple Storey (3 Floors)', description: 'Multi-family joint living or high-density rental units' },
      { label: 'Double Storey + Basement', value: 'Double Storey with Basement', description: 'Includes subterranean media lounge and guest suites' },
    ],
  },
  {
    id: 'q_bedrooms_ground',
    category: 'rooms',
    question: 'How many bedrooms do you need on the Ground Floor?',
    whyExplanation: 'Pakistani families typically locate parents/elderly suites on the ground floor to eliminate stair climbing.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: '1 Master Bedroom Suite', value: '1 Bedroom Ground', description: 'Maximizes ground floor living, drawing, and open garden space' },
      { label: '2 Bedrooms (Master + Guest/Parents)', value: '2 Bedrooms Ground', description: 'Most popular layout: 1 master suite + 1 parents bedroom' },
      { label: '3 Bedrooms (High Ground Density)', value: '3 Bedrooms Ground', description: 'Recommended only for plots 10 Marla or larger' },
      { label: 'No Ground Bedrooms (Open Commercial/Lounge)', value: '0 Bedrooms Ground', description: 'Entire ground dedicated to entertainment/formal zones' },
    ],
  },
  {
    id: 'q_bedrooms_upper',
    category: 'rooms',
    question: 'How many bedrooms do you need on the First Floor / Upper Level?',
    whyExplanation: 'Upper level rooms accommodate children, private study nooks, and access to the front balcony/terrace.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: '2 Bedrooms with Attached Baths', value: '2 Bedrooms First Floor', description: 'Balanced layout with generous open terrace' },
      { label: '3 Bedrooms with Attached Baths', value: '3 Bedrooms First Floor', description: 'Ideal for 3 children; includes family TV lounge' },
      { label: '4 Bedrooms (High Capacity)', value: '4 Bedrooms First Floor', description: 'For large joint families; requires 10 Marla or 1 Kanal' },
      { label: '1 Bedroom Suite + Large Terrace', value: '1 Bedroom First Floor', description: 'Open rooftop leisure and barbecue pavilion' },
    ],
  },
  {
    id: 'q_drawing_dining',
    category: 'privacy',
    question: 'What are your preferences for the Drawing Room and Guest Privacy?',
    whyExplanation: 'Pakistani cultural standards prioritize screening formal male/guest visitors from family living areas.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: 'Independent Drawing Room with Powder Bath', value: 'Separate Drawing + Powder Bath', description: 'Direct porch entrance; guests never cross family lounge' },
      { label: 'Interconnected Drawing & Formal Dining', value: 'Drawing & Dining Interconnected', description: 'Traditional formal hosting suite with sliding wooden partition' },
      { label: 'Open Concept Contemporary Living', value: 'Open Concept Living', description: 'Westernized open floor layout with visual divider screen' },
    ],
  },
  {
    id: 'q_kitchen_type',
    category: 'kitchens',
    question: 'What is your preferred Kitchen configuration?',
    whyExplanation: 'The dual-kitchen combo isolates heavy oil/fry fumes from open architectural living spaces.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: 'Dual Kitchen: Show Kitchen + Dirty/Mess Kitchen', value: 'Show Kitchen + Dirty Fry Kitchen', description: 'Show island kitchen for family + enclosed wet kitchen for desi cooking' },
      { label: 'Large Single Contemporary Kitchen', value: 'Single Contemporary Enclosed Kitchen', description: 'Spacious 12x14 ft kitchen with breakfast island' },
      { label: 'Fully Open American Island Kitchen', value: 'Open American Island Kitchen', description: 'Connected seamlessly with the family TV lounge' },
    ],
  },
  {
    id: 'q_parking_porch',
    category: 'parking',
    question: 'What car parking capacity is required in the front porch?',
    whyExplanation: 'Porch beam structural spans require column calculations and clearance from main entrance stairs.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: '1 Car Porch (Compact)', value: '1 Car Capacity', description: 'Minimum 10 x 18 ft clear parking bay' },
      { label: '2 Cars Side-by-Side (Standard)', value: '2 Cars Capacity', description: 'Minimum 18 x 18 ft wide porch (Ideal for 10 Marla)' },
      { label: '3 to 4 Cars (Spacious Luxury)', value: '3-4 Cars Capacity', description: 'Driveway porch with tandem or double-wide bay (1 Kanal)' },
    ],
  },
  {
    id: 'q_ventilation_ots',
    category: 'ventilation',
    question: 'How should natural ventilation and internal daylighting be handled?',
    whyExplanation: 'Pakistani residential row houses share boundary walls; central Open-To-Sky (OTS) shafts prevent dark, suffocating inner rooms.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: 'Central OTS Lightwell + Courtyard', value: 'Central OTS Shaft with Landscaping', description: 'Brings cross-breeze and sunlight into central washrooms and lounge' },
      { label: 'Rear Setback OTS Only', value: 'Rear OTS Setback Only', description: 'Relies on rear 5ft setback for air exchanges' },
      { label: 'Double Height Atrium with Skylight', value: 'Double Height Skylight Atrium', description: 'Dramatic natural light pouring down from roof to ground level' },
    ],
  },
  {
    id: 'q_arch_style',
    category: 'style',
    question: 'Which architectural elevation and facade style do you envision?',
    whyExplanation: 'Elevation style determines exterior materials (Grooves, Travertine, Spanish Tiles, Jaali screens) and 3D massing.',
    required: true,
    responseType: 'selectable',
    presetOptions: [
      { label: 'Modern Contemporary (Cantilevers & Glass)', value: 'Modern Contemporary', description: 'Floating cantilever slabs, large windows, dark grey stone trims' },
      { label: 'Spanish Hacienda Villa (Arches & Tiles)', value: 'Spanish Villa', description: 'Terracotta roof tiles, rounded arches, wrought iron balconies' },
      { label: 'Traditional Pakistani (Brick & Timber Jaali)', value: 'Traditional Pakistani', description: 'Exposed clay brick, wooden louvered screens, earthy tones' },
      { label: 'Classical Neo-Colonial (Pillars & Cornices)', value: 'Classical Neo-Colonial', description: 'Symmetrical facade, ornamental crown moldings, stately pillars' },
      { label: 'Ultra Minimalist (Cubist Monolith)', value: 'Minimalist', description: 'Pure geometric volumes, concealed rainwater downspouts, crisp lines' },
    ],
  },
  {
    id: 'q_special_budget',
    category: 'special',
    question: 'Do you have any special requirements or specific budget tier?',
    whyExplanation: 'Captures specialized needs like servant quarters, solar utility shafts, prayer area, or budget constraints.',
    required: false,
    responseType: 'selectable',
    presetOptions: [
      { label: 'Rooftop Servant Room + Prayer Area (Standard Luxury)', value: 'Servant Quarter + Prayer Room', description: 'Servant room on roof with independent staircase access' },
      { label: 'Elevator / Lift Shaft Provision', value: 'Elevator Shaft Included', description: 'Civil shaft prepared for future residential traction lift' },
      { label: 'Economical Construction Budget Priority', value: 'Economical Construction', description: 'Optimized structural spans to minimize steel and concrete tonnage' },
      { label: 'High-End Luxury Finishes', value: 'Luxury Finishes', description: 'Imported porcelain tiles, double glazed Low-E acoustic glass' },
    ],
    placeholder: 'e.g. My mother cannot climb stairs. Need wide doorways for wheelchair access.',
  },
];

export const ConversationalInterview: React.FC<Props> = ({
  onCompleteInterview,
  onBackToModeSelect,
}) => {
  const [session, setSession] = useState<InterviewSessionData>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY_INTERVIEW);
      if (saved) return JSON.parse(saved);
    } catch {
      // Fallback
    }
    return {
      id: `int_${Date.now()}`,
      startedAt: new Date().toISOString(),
      lastSavedAt: new Date().toISOString(),
      currentStepIndex: 0,
      answers: {},
      skippedIds: [],
      conversationLog: [],
      isComplete: false,
    };
  });

  const [customText, setCustomText] = useState('');
  const [saveToast, setSaveToast] = useState(false);

  // Auto-save interview state
  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY_INTERVIEW, JSON.stringify(session));
    } catch {
      // storage error
    }
  }, [session]);

  const currentQ = INTERVIEW_QUESTIONS[session.currentStepIndex];
  const totalQuestions = INTERVIEW_QUESTIONS.length;
  const progressPercent = Math.round(((session.currentStepIndex) / totalQuestions) * 100);

  const handleSelectOption = (value: string) => {
    saveAnswer(value);
  };

  const handleCustomSubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!customText.trim()) return;
    saveAnswer(customText.trim());
    setCustomText('');
  };

  const saveAnswer = (answerValue: string) => {
    if (!currentQ) return;

    const newAnswers = { ...session.answers, [currentQ.id]: answerValue };
    const newLog = [
      ...session.conversationLog,
      { role: 'architect' as const, text: currentQ.question, timestamp: new Date().toISOString() },
      { role: 'user' as const, text: answerValue, timestamp: new Date().toISOString() },
    ];

    const nextIndex = session.currentStepIndex + 1;
    const isFinished = nextIndex >= totalQuestions;

    const updatedSession: InterviewSessionData = {
      ...session,
      currentStepIndex: nextIndex,
      answers: newAnswers,
      conversationLog: newLog,
      lastSavedAt: new Date().toISOString(),
      isComplete: isFinished,
    };

    setSession(updatedSession);

    if (isFinished) {
      compileInterviewToStructuredRequirements(newAnswers);
    }
  };

  const handlePreviousQuestion = () => {
    if (session.currentStepIndex > 0) {
      setSession((prev) => ({
        ...prev,
        currentStepIndex: prev.currentStepIndex - 1,
      }));
    }
  };

  const handleSkipQuestion = () => {
    if (!currentQ) return;
    saveAnswer('Let the AI Architect optimize this according to local standard practice.');
  };

  const handleSaveAndResumeLater = () => {
    setSaveToast(true);
    setTimeout(() => setSaveToast(false), 3000);
  };

  const handleResetInterview = () => {
    if (window.confirm('Reset this interview and start fresh? All saved answers will be cleared.')) {
      const fresh: InterviewSessionData = {
        id: `int_${Date.now()}`,
        startedAt: new Date().toISOString(),
        lastSavedAt: new Date().toISOString(),
        currentStepIndex: 0,
        answers: {},
        skippedIds: [],
        conversationLog: [],
        isComplete: false,
      };
      setSession(fresh);
      localStorage.removeItem(STORAGE_KEY_INTERVIEW);
    }
  };

  // Turn all interview answers into the mandatory 11-section prompt structure
  const compileInterviewToStructuredRequirements = (answers: Record<string, string>) => {
    const plotStr = answers['q_plot_size'] || '35x65 ft (10 Marla)';
    let width = 35;
    let length = 65;
    if (plotStr.includes('50x90') || plotStr.includes('1 Kanal')) { width = 50; length = 90; }
    else if (plotStr.includes('30x52') || plotStr.includes('7 Marla')) { width = 30; length = 52.5; }
    else if (plotStr.includes('25x45') || plotStr.includes('5 Marla')) { width = 25; length = 45; }

    const floorStr = answers['q_floors'] || 'Double Storey (2 Floors)';
    let floors = 2;
    if (floorStr.includes('Single')) floors = 1;
    if (floorStr.includes('Triple')) floors = 3;

    const city = answers['q_city_society'] || 'Islamabad (CDA/DHA)';
    const orientation = answers['q_plot_orientation'] || 'North Facing';
    const styleChoice = (answers['q_arch_style'] as ArchitecturalStyle) || 'Modern Contemporary';
    const groundBedrooms = answers['q_bedrooms_ground'] || '2 Bedrooms Ground';
    const upperBedrooms = answers['q_bedrooms_upper'] || '2 Bedrooms First Floor';
    const parking = answers['q_parking_porch'] || '2 Cars Capacity';
    const kitchen = answers['q_kitchen_type'] || 'Show Kitchen + Dirty Fry Kitchen';
    const guestPrivacy = answers['q_drawing_dining'] || 'Separate Drawing + Powder Bath';
    const ventilation = answers['q_ventilation_ots'] || 'Central OTS Shaft with Landscaping';
    const specials = answers['q_special_budget'] || 'Standard Luxury Construction';

    const coveredArea = Math.round(width * length * (floors === 1 ? 0.72 : floors === 2 ? 1.48 : 2.1));

    const sections: ArchitecturalPromptSections = {
      siteAndPlot: {
        dimensions: plotStr,
        widthFt: width,
        lengthFt: length,
        orientation,
        city: city.split(' ')[0],
        society: city,
        roadDirection: '40ft Front Access Road',
        cornerPlot: orientation.includes('Corner'),
        northDirection: orientation,
      },
      buildingConfiguration: {
        floors,
        totalCoveredAreaSqFt: coveredArea,
        structureType: 'Reinforced Concrete Framework with Local Brick Masonry',
        basementSupported: floorStr.includes('Basement'),
        mumtyRooftop: true,
      },
      floorRequirements: [
        {
          floorNumber: 1,
          floorName: 'Ground Floor',
          rooms: [groundBedrooms, 'Drawing Room', guestPrivacy, kitchen, 'TV Lounge', parking],
          notes: 'Independent visitor circulation; elder-friendly zero threshold floors',
        },
        ...(floors >= 2
          ? [
              {
                floorNumber: 2,
                floorName: 'First Floor',
                rooms: [upperBedrooms, 'Upper Lounge', 'Front Terrace Balcony'],
                notes: 'Private children retreat with shared terrace',
              },
            ]
          : []),
        {
          floorNumber: floors + 1,
          floorName: 'Rooftop Level',
          rooms: ['Overhead Water Tank', 'Mumty Stair Tower', 'Servant Quarters'],
          notes: 'Full waterproofing and tile finishing for solar panels',
        },
      ],
      roomSchedule: [
        { id: 'rs_1', name: 'Drawing Room', dimensions: '14 x 16 ft', floor: 'Ground Floor', attachedBath: false, notes: guestPrivacy },
        { id: 'rs_2', name: 'Master Suite 1', dimensions: '14 x 15 ft', floor: 'Ground Floor', attachedBath: true, notes: 'Ground level parent room' },
        { id: 'rs_3', name: 'Family TV Lounge', dimensions: '16 x 18 ft', floor: 'Ground Floor', attachedBath: false, notes: 'Central circulation' },
        { id: 'rs_4', name: 'Main Kitchen', dimensions: '10 x 12 ft', floor: 'Ground Floor', attachedBath: false, notes: kitchen },
        { id: 'rs_5', name: 'Dirty / Mess Kitchen', dimensions: '7 x 8 ft', floor: 'Ground Floor', attachedBath: false, notes: 'Direct service exit' },
        ...(floors >= 2
          ? [
              { id: 'rs_6', name: 'Bedroom 2', dimensions: '13 x 14 ft', floor: 'First Floor', attachedBath: true, notes: 'Front terrace view' },
              { id: 'rs_7', name: 'Bedroom 3', dimensions: '13 x 14 ft', floor: 'First Floor', attachedBath: true, notes: 'OTS ventilation' },
            ]
          : []),
      ],
      doorsAndWindows: {
        doorSpecs: 'Main entrance double leaf hardwood 4.5x8 ft; internal doors flush walnut 3.5x7 ft',
        windowSpecs: 'Double glazed Low-E aluminum windows with insect netting',
        glazingType: 'Acoustic Sound-Proofing 12mm DGU',
        circulationNotes: 'Direct guest entry from car porch without exposing private TV lounge',
      },
      privacyAndCirculation: {
        separateGuestAccess: true,
        servantAccess: specials.includes('Servant'),
        familyPrivacyShield: true,
        doubleHeightFoyer: true,
        details: 'Pakistani cultural separation between formal guest drawing and family quarters strictly maintained.',
      },
      parking: {
        capacityCars: parking.includes('1') ? 1 : parking.includes('3') ? 3 : 2,
        porchType: `${parking} with cantilever beam`,
        notes: 'Clear turning radius from main entrance gate',
      },
      ventilationAndLighting: {
        otsCourtyards: true,
        crossVentilation: true,
        naturalLightOrientation: ventilation,
      },
      architecturalStyle: styleChoice,
      applicableBuildingBylaws: [
        city.includes('Islamabad') ? 'CDA Islamabad 2020 Building Bylaws (7.5ft front, 5ft rear)' : 'LDA Lahore Building Bylaws 2019 (5ft front, 3ft rear)',
      ],
      budgetAndSpecialRequirements: {
        budgetTier: specials.includes('Economical') ? 'economical' : 'balanced',
        estimatedBudgetPKR: Math.round(coveredArea * 4950),
        specialRequirements: `${specials}. Orientation: ${orientation}. Style: ${styleChoice}.`,
      },
    };

    const compiledText = `Design a ${styleChoice} ${floors}-storey residential house on a ${plotStr} plot in ${city}. The design must include ${groundBedrooms} on the ground floor and ${upperBedrooms} on the first floor. Provide ${guestPrivacy}, a dual kitchen configuration with ${kitchen}, a porch accommodating ${parking}, and ensure ${ventilation} with ${specials}. Comply strictly with municipal setbacks.`;

    const conflicts: PromptConflictAlert[] = [];
    if (width <= 25 && parking.includes('2')) {
      conflicts.push({
        id: 'conf_porch_interview',
        section: 'parking',
        severity: 'error',
        title: 'Porch Width Exceeds Plot Width',
        description: '2 cars require 18ft clear space. On a 25ft 5 Marla plot, this restricts entrance hall clearance.',
        suggestedFix: 'Recommend 1 large SUV bay or tandem front-to-back parking.',
      });
    }

    onCompleteInterview({
      rawAnswers: answers,
      sections,
      compiledText,
      conflicts,
    });
  };

  return (
    <div className="space-y-6">
      {/* Header with Progress Bar */}
      <div className="bg-white border border-[#E2E7E1] rounded-2xl p-6 shadow-xs">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-[#23483D] text-white rounded-xl shadow-xs">
              <MessageSquare className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-[#202923] font-heading">
                Method 2: AI Conversational Architectural Interview
              </h2>
              <p className="text-xs text-[#68736C]">
                Interactive step-by-step interview. Answer one question at a time or pick from verified Pakistani residential presets.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleSaveAndResumeLater}
              className="text-xs text-[#23483D] font-semibold flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DCE7DE] hover:bg-[#EEF4F0] transition-colors"
            >
              <Save className="h-3.5 w-3.5" />
              Save Progress
            </button>
            <button
              type="button"
              onClick={handleResetInterview}
              className="text-xs text-stone-500 hover:text-stone-700 flex items-center gap-1 px-2 py-1.5"
              title="Reset interview"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* Progress Tracker */}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-[11px] font-semibold">
            <span className="text-[#23483D]">
              Question {Math.min(session.currentStepIndex + 1, totalQuestions)} of {totalQuestions} ({currentQ?.category?.toUpperCase()})
            </span>
            <span className="text-[#68736C]">{progressPercent}% Completed</span>
          </div>
          <div className="w-full bg-[#E2E7E1] h-2 rounded-full overflow-hidden">
            <div
              className="bg-[#23483D] h-full transition-all duration-300 ease-out"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
        </div>

        {saveToast && (
          <div className="mt-3 p-2 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs rounded-lg flex items-center gap-2 animate-fadeIn">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            <span>Interview progress saved to local session. You can safely return anytime.</span>
          </div>
        )}
      </div>

      {/* Main Single Question Box */}
      {currentQ && (
        <div className="bg-white border-2 border-[#23483D] rounded-2xl p-6 sm:p-8 shadow-sm space-y-6 animate-fadeIn">
          {/* Question Header */}
          <div>
            <div className="flex items-center gap-2 mb-2">
              <span className="text-[10px] font-bold uppercase tracking-wider bg-[#EEF4F0] text-[#23483D] px-2.5 py-0.5 rounded-full">
                Step {session.currentStepIndex + 1} • {currentQ.category}
              </span>
              {currentQ.required && (
                <span className="text-[10px] text-amber-700 font-semibold">• Required</span>
              )}
            </div>
            <h3 className="text-lg font-bold text-[#202923] font-heading leading-snug">
              {currentQ.question}
            </h3>
            {currentQ.whyExplanation && (
              <p className="text-xs text-[#68736C] mt-1.5 flex items-start gap-1.5 leading-relaxed bg-[#F9FAF8] p-3 rounded-xl border border-[#E2E7E1]">
                <HelpCircle className="h-4 w-4 text-[#23483D] shrink-0 mt-0.5" />
                <span><strong>Architectural Context:</strong> {currentQ.whyExplanation}</span>
              </p>
            )}
          </div>

          {/* Preset Options Grid */}
          {currentQ.presetOptions && currentQ.presetOptions.length > 0 && (
            <div className="space-y-2.5">
              <span className="text-xs font-semibold text-[#202923] block">
                Select from verified standard options:
              </span>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {currentQ.presetOptions.map((opt, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => handleSelectOption(opt.value)}
                    className="text-left p-4 rounded-xl border border-[#E2E7E1] bg-white hover:border-[#23483D] hover:bg-[#F7F7F2] transition-all group flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-xs font-bold text-[#202923] group-hover:text-[#23483D] transition-colors">
                          {opt.label}
                        </span>
                        <ChevronRight className="h-4 w-4 text-[#A0ABA4] group-hover:text-[#23483D] transition-transform group-hover:translate-x-0.5" />
                      </div>
                      {opt.description && (
                        <p className="text-[11px] text-[#68736C] leading-relaxed">
                          {opt.description}
                        </p>
                      )}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Free Text Input Fallback */}
          <form onSubmit={handleCustomSubmit} className="space-y-3 pt-2 border-t border-[#E2E7E1]">
            <label className="text-xs font-semibold text-[#202923] block">
              Or provide custom specifications in your own words:
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                value={customText}
                onChange={(e) => setCustomText(e.target.value)}
                placeholder={currentQ.placeholder || 'Type specific answer and press Enter...'}
                className="flex-1 bg-[#F9FAF8] border border-[#E2E7E1] rounded-xl px-4 py-2.5 text-xs text-[#202923] focus:outline-none focus:border-[#23483D] focus:ring-1 focus:ring-[#23483D]"
              />
              <button
                type="submit"
                disabled={!customText.trim()}
                className="px-5 py-2.5 rounded-xl bg-[#23483D] hover:bg-[#1A372E] text-white text-xs font-semibold disabled:opacity-40 transition-colors flex items-center gap-1.5"
              >
                <span>Submit</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </form>

          {/* Navigation Controls */}
          <div className="pt-4 border-t border-[#E2E7E1] flex items-center justify-between">
            <button
              type="button"
              onClick={handlePreviousQuestion}
              disabled={session.currentStepIndex === 0}
              className="text-xs text-[#202923] hover:text-[#23483D] disabled:opacity-30 flex items-center gap-1.5 font-semibold px-3 py-2 rounded-lg hover:bg-[#F7F7F2] transition-colors"
            >
              <ArrowLeft className="h-4 w-4" />
              <span>Back</span>
            </button>

            <button
              type="button"
              onClick={handleSkipQuestion}
              className="text-xs text-[#68736C] hover:text-[#202923] font-medium"
            >
              Let Architect Decide (Skip)
            </button>
          </div>
        </div>
      )}

      {/* Answer History & Review Drawer */}
      {Object.keys(session.answers).length > 0 && (
        <div className="bg-[#F9FAF8] border border-[#E2E7E1] rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-[#202923] flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4 text-[#23483D]" />
              Captured Interview Answers ({Object.keys(session.answers).length})
            </span>
            <span className="text-[11px] text-[#68736C]">Click any answer to edit</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5 text-xs">
            {Object.entries(session.answers).map(([qid, val]) => {
              const qObj = INTERVIEW_QUESTIONS.find((q) => q.id === qid);
              return (
                <div key={qid} className="p-2.5 bg-white border border-[#E2E7E1] rounded-lg">
                  <p className="text-[10px] uppercase font-bold text-[#68736C]">{qObj?.category || qid}</p>
                  <p className="font-semibold text-[#202923] truncate">{val}</p>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
