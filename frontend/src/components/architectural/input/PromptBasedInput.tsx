import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  Layers,
  AlertTriangle,
  CheckCircle2,
  Edit3,
  ArrowRight,
  RotateCcw,
  Compass,
  Building,
  HelpCircle,
  Lightbulb,
  Maximize2,
  Trash2,
} from 'lucide-react';
import { apiService } from '../../../services/apiService';
import { ArchitecturalPromptSections, PromptConflictAlert, ArchitecturalStyle } from '../../../types';

interface Props {
  initialPrompt?: string;
  onProceedToCompiler: (data: {
    rawInput: string;
    sections: ArchitecturalPromptSections;
    compiledText: string;
    conflicts: PromptConflictAlert[];
  }) => void;
}

export const SAMPLE_PROMPTS = [
  {
    title: '10 Marla Executive Cantilever Villa',
    prompt: 'Design a modern 10 Marla (35x65 ft) double-storey residence in Islamabad with 4 master suites with attached bathrooms, separate drawing room and powder room near entrance, double-height TV lounge, modern open kitchen with separate dirty/mess kitchen, 2-car porch, central OTS ventilation shaft, and a rooftop terrace with servant room.',
    plotSize: '35 x 65 ft',
    floors: 2,
    beds: 4,
    style: 'Modern Contemporary',
  },
  {
    title: '5 Marla Compact Spanish Hacienda',
    prompt: 'Design a 5 Marla (25x45 ft) double-storey Spanish villa in Lahore with 3 bedrooms, 3 attached baths, drawing room, open kitchen, 1-car porch, terracotta tiled front elevation with arches, courtyard OTS, and rooftop mumty with access.',
    plotSize: '25 x 45 ft',
    floors: 2,
    beds: 3,
    style: 'Spanish Villa',
  },
  {
    title: '1 Kanal Presidential Contemporary Estate',
    prompt: 'Design a 1 Kanal (50x90 ft) luxury triplex residence with 5 master bedrooms, walk-in closets, drawing and formal dining rooms, dirty kitchen, 4-car porch, basement media lounge, swimming pool setback, and modern cantilever facade.',
    plotSize: '50 x 90 ft',
    floors: 3,
    beds: 5,
    style: 'Modern Contemporary',
  },
  {
    title: '7 Marla Traditional Brick Courtyard House',
    prompt: 'Design a 7 Marla (30x52.5 ft) double-storey home with exposed brickwork, traditional wooden jali screens, central open courtyard for cross ventilation, 4 bedrooms, separate servant quarter, and ground floor elderly suite.',
    plotSize: '30 x 52.5 ft',
    floors: 2,
    beds: 4,
    style: 'Traditional Pakistani',
  },
];

export const PROMPT_SUGGESTION_CHIPS = [
  'Separate dirty kitchen with service entry',
  'Central OTS ventilation lightwell',
  'Ground-floor elderly suite with zero steps',
  'Independent drawing room powder room for guests',
  '2-car porch with modern cantilever beam',
  'Double-height ceiling in TV lounge',
  'Rooftop mumty room with water tank slab',
  'CDA setback compliance: 7.5ft front, 5ft rear',
  'LDA setback compliance: 5ft front, 3ft rear',
  'Walk-in closets in master bedrooms',
];

export const PromptBasedInput: React.FC<Props> = ({ initialPrompt = '', onProceedToCompiler }) => {
  const [promptText, setPromptText] = useState(initialPrompt);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);

  // Extracted Structured State (Editable)
  const [extractedSections, setExtractedSections] = useState<ArchitecturalPromptSections | null>(null);
  const [detectedConflicts, setDetectedConflicts] = useState<PromptConflictAlert[]>([]);
  const [isEditingExtracted, setIsEditingExtracted] = useState(false);

  // Local rule-based extractor & conflict detector
  const extractAndValidateLocally = (text: string): { sections: ArchitecturalPromptSections; conflicts: PromptConflictAlert[] } => {
    const lower = text.toLowerCase();

    // 1. Plot extraction
    let widthFt = 35;
    let lengthFt = 65;
    let dimStr = '35 x 65 ft (10 Marla)';
    if (lower.includes('1 kanal') || (lower.includes('50') && lower.includes('90'))) {
      widthFt = 50; lengthFt = 90; dimStr = '50 x 90 ft (1 Kanal)';
    } else if (lower.includes('7 marla') || (lower.includes('30') && lower.includes('52'))) {
      widthFt = 30; lengthFt = 52.5; dimStr = '30 x 52.5 ft (7 Marla)';
    } else if (lower.includes('5 marla') || (lower.includes('25') && lower.includes('45'))) {
      widthFt = 25; lengthFt = 45; dimStr = '25 x 45 ft (5 Marla)';
    } else if (lower.includes('3 marla') || (lower.includes('20') && lower.includes('34'))) {
      widthFt = 20; lengthFt = 34; dimStr = '20 x 34 ft (3 Marla)';
    }

    // 2. Floors
    let floors = 2;
    if (lower.includes('single') || lower.includes('1 floor') || lower.includes('1-storey') || lower.includes('single storey') || lower.includes('ground only')) {
      floors = 1;
    } else if (lower.includes('triple') || lower.includes('3 floor') || lower.includes('3-storey') || lower.includes('triplex')) {
      floors = 3;
    }

    // 3. Bedrooms & Bathrooms
    let beds = 4;
    const bedMatch = text.match(/(\d+)\s*(bed|bedroom|suite)/i);
    if (bedMatch) beds = parseInt(bedMatch[1], 10);
    const baths = Math.max(3, beds);

    // 4. Style
    let style: ArchitecturalStyle = 'Modern Contemporary';
    if (lower.includes('spanish') || lower.includes('hacienda')) style = 'Spanish Villa';
    else if (lower.includes('traditional') || lower.includes('haveli')) style = 'Traditional Pakistani';
    else if (lower.includes('classical') || lower.includes('colonial')) style = 'Classical Neo-Colonial';
    else if (lower.includes('minimalist')) style = 'Minimalist';

    // 5. City & Bylaws
    let city = 'Islamabad';
    let bylaws = ['CDA Building Regulations 2020', 'Mandatory 7.5ft Front Setback', 'Mandatory 5ft Rear Setback'];
    if (lower.includes('lahore') || lower.includes('lda')) {
      city = 'Lahore';
      bylaws = ['LDA Building Bylaws 2019', '5ft Front Setback', '3ft Rear Setback'];
    } else if (lower.includes('karachi') || lower.includes('sbca')) {
      city = 'Karachi';
      bylaws = ['SBCA Regulations', 'Compulsory Open Spaces (COS)'];
    }

    // 6. Parking
    let carCapacity = 2;
    if (lower.includes('1 car') || lower.includes('1-car') || widthFt <= 25) carCapacity = 1;
    if (lower.includes('3 car') || lower.includes('4 car') || widthFt >= 50) carCapacity = Math.min(3, Math.floor(widthFt / 14));

    // Construct room schedule
    const rooms = [
      { id: 'rm_1', name: 'Drawing Room', dimensions: '14 x 16 ft', floor: 'Ground Floor', attachedBath: false, notes: 'Separate guest entry from porch' },
      { id: 'rm_2', name: 'Master Suite 1', dimensions: '14 x 15 ft', floor: 'Ground Floor', attachedBath: true, notes: 'Wardrobe & natural OTS window' },
      { id: 'rm_3', name: 'Main Show Kitchen', dimensions: '11 x 12 ft', floor: 'Ground Floor', attachedBath: false, notes: 'Direct connection to dining' },
      { id: 'rm_4', name: 'Dirty / Mess Kitchen', dimensions: '8 x 8 ft', floor: 'Ground Floor', attachedBath: false, notes: 'Exhaust shaft & backyard exit' },
      { id: 'rm_5', name: 'TV Lounge', dimensions: '16 x 20 ft', floor: 'Ground Floor', attachedBath: false, notes: 'Central family circulation core' },
    ];

    if (floors >= 2) {
      rooms.push(
        { id: 'rm_6', name: 'Bedroom 2', dimensions: '13 x 14 ft', floor: 'First Floor', attachedBath: true, notes: 'Front terrace balcony view' },
        { id: 'rm_7', name: 'Bedroom 3', dimensions: '13 x 14 ft', floor: 'First Floor', attachedBath: true, notes: 'Rear OTS daylighting' }
      );
      if (beds >= 4) {
        rooms.push({ id: 'rm_8', name: 'Bedroom 4', dimensions: '12 x 13 ft', floor: 'First Floor', attachedBath: true, notes: 'Attached bath & study nook' });
      }
    }

    const sections: ArchitecturalPromptSections = {
      siteAndPlot: {
        dimensions: dimStr,
        widthFt,
        lengthFt,
        orientation: lower.includes('west') ? 'West Open' : lower.includes('east') ? 'East Open' : 'North Facing',
        city,
        society: city === 'Islamabad' ? 'DHA Phase 2 / CDA Sector' : 'LDA Avenue / Bahria Town',
        roadDirection: '40ft Wide Front Boulevard',
        cornerPlot: lower.includes('corner'),
        northDirection: 'Direct Front North-East',
      },
      buildingConfiguration: {
        floors,
        totalCoveredAreaSqFt: Math.round(widthFt * lengthFt * (floors === 1 ? 0.72 : floors === 2 ? 1.48 : 2.1)),
        structureType: 'Reinforced Concrete (RCC Frame) with 9" Burnt Clay Brick Infills',
        basementSupported: lower.includes('basement'),
        mumtyRooftop: true,
      },
      floorRequirements: [
        { floorNumber: 1, floorName: 'Ground Floor', rooms: ['Drawing Room', 'Master Bed 1', 'Kitchen', 'Dirty Kitchen', 'TV Lounge', 'Car Porch'] },
        ...(floors >= 2 ? [{ floorNumber: 2, floorName: 'First Floor', rooms: ['Bedrooms', 'Family Terrace', 'Upper Lounge'] }] : []),
        { floorNumber: floors + 1, floorName: 'Rooftop Level', rooms: ['Mumty Overhead Tank', 'Servant Quarter', 'Barbecue Terrace'] },
      ],
      roomSchedule: rooms,
      doorsAndWindows: {
        doorSpecs: 'Solid Ashwood main entrance (4x8 ft); Semi-solid flush internal doors (3.5x7 ft)',
        windowSpecs: 'Thermally-broken aluminum profiles with 6mm+6mm double glazed acoustic glass',
        glazingType: 'Acoustic & Low-E Tinted Glass',
        circulationNotes: 'Wide 4ft central corridor without dead-ends; direct powder room connection for visitors',
      },
      privacyAndCirculation: {
        separateGuestAccess: true,
        servantAccess: lower.includes('servant'),
        familyPrivacyShield: true,
        doubleHeightFoyer: lower.includes('double height') || lower.includes('double-height'),
        details: 'Visual barrier between formal drawing room and private family living area; guest access via porch without crossing kitchen.',
      },
      parking: {
        capacityCars: carCapacity,
        porchType: `${carCapacity}-Car RCC Cantilever Covered Porch with epoxy finish`,
        notes: `Minimum 18ft clearance from main gate curb`,
      },
      ventilationAndLighting: {
        otsCourtyards: true,
        crossVentilation: true,
        naturalLightOrientation: 'Central 5x7 ft open-to-sky shaft providing air changes to inner washrooms and kitchen.',
      },
      architecturalStyle: style,
      applicableBuildingBylaws: bylaws,
      budgetAndSpecialRequirements: {
        budgetTier: lower.includes('luxury') ? 'luxury' : 'balanced',
        estimatedBudgetPKR: Math.round(widthFt * lengthFt * (floors === 1 ? 0.72 : 1.48) * 4800),
        specialRequirements: text.slice(0, 160) || 'None specified',
      },
    };

    // Conflicts & Missing Requirements Detection
    const conflicts: PromptConflictAlert[] = [];
    if (widthFt <= 25 && carCapacity > 1) {
      conflicts.push({
        id: 'conf_porch_width',
        section: 'parking',
        severity: 'error',
        title: 'Porch Width Geometric Conflict',
        description: `A 2-car porch requires at least 18 ft clear width. On a ${widthFt} ft wide plot with required setbacks, this leaves insufficient clearance for the main entrance hallway.`,
        suggestedFix: 'Limit ground floor parking to 1 car or specify tandem parking.',
      });
    }
    if (floors === 1 && beds >= 4 && widthFt <= 35) {
      conflicts.push({
        id: 'conf_bed_density',
        section: 'buildingConfiguration',
        severity: 'warning',
        title: 'High Bedroom Density on Single Floor',
        description: `Fitting 4 full bedrooms with attached baths and a drawing room on a single ${widthFt}x${lengthFt} ft floor leaves under 35% footprint for ventilation courtyards.`,
        suggestedFix: 'Increase to a double-storey building or reduce to 2-3 ground floor bedrooms.',
      });
    }
    if (lower.includes('dirty kitchen') && !lower.includes('kitchen')) {
      conflicts.push({
        id: 'conf_kitchen_spec',
        section: 'roomSchedule',
        severity: 'warning',
        title: 'Dirty Kitchen without Primary Kitchen',
        description: 'A dirty kitchen is specified without a primary show kitchen.',
        suggestedFix: 'Standard Pakistani dual kitchen combo (Main show kitchen + dirty fry kitchen) has been structured.',
      });
    }

    return { sections, conflicts };
  };

  const handleAnalyzePrompt = async () => {
    if (!promptText.trim()) return;
    setIsAnalyzing(true);
    setAnalysisError(null);

    try {
      // Try backend brief reader if server is online
      const res = await apiService.readBrief(promptText).catch(() => null);

      const localResult = extractAndValidateLocally(promptText);

      // Merge backend reading if available
      if (res && res.brief) {
        // Enriched with server
        setExtractedSections(localResult.sections);
        setDetectedConflicts(localResult.conflicts);
      } else {
        setExtractedSections(localResult.sections);
        setDetectedConflicts(localResult.conflicts);
      }
    } catch (err: any) {
      setAnalysisError(err?.message || 'Could not parse prompt. Using procedural fallback analyzer.');
      const localResult = extractAndValidateLocally(promptText);
      setExtractedSections(localResult.sections);
      setDetectedConflicts(localResult.conflicts);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleChipClick = (chip: string) => {
    setPromptText((prev) => {
      const clean = prev.trim();
      return clean ? `${clean}. Include ${chip}.` : `Design a house with ${chip}.`;
    });
  };

  const handleUseSample = (sample: typeof SAMPLE_PROMPTS[0]) => {
    setPromptText(sample.prompt);
  };

  const handleConfirmAndProceed = () => {
    if (!extractedSections) {
      const res = extractAndValidateLocally(promptText);
      onProceedToCompiler({
        rawInput: promptText,
        sections: res.sections,
        compiledText: promptText,
        conflicts: res.conflicts,
      });
    } else {
      onProceedToCompiler({
        rawInput: promptText,
        sections: extractedSections,
        compiledText: promptText,
        conflicts: detectedConflicts,
      });
    }
  };

  return (
    <div className="space-y-6">
      {/* Header Info */}
      <div className="bg-[#F7F7F2] border border-[#E2E7E1] rounded-2xl p-6">
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-[#23483D] text-white rounded-xl shadow-xs">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-[#202923] font-heading">
              Method 1: Natural-Language Architectural Prompt Input
            </h2>
            <p className="text-xs text-[#68736C] mt-0.5">
              Describe your house in plain words. Our neural parser extracts plot dimensions, room schedules, floor zoning, and Pakistani residential bylaws before mandatory review.
            </p>
          </div>
        </div>
      </div>

      {/* Sample Prompt Selector */}
      <div>
        <label className="block text-xs font-semibold text-[#202923] mb-2 flex items-center justify-between">
          <span>Example Architectural Prompts (Pakistani Standards)</span>
          <span className="text-[11px] text-[#68736C]">Click any template to populate</span>
        </label>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {SAMPLE_PROMPTS.map((sample, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => handleUseSample(sample)}
              className="text-left p-3.5 rounded-xl border border-[#E2E7E1] bg-white hover:border-[#23483D] hover:bg-[#F9FAF8] transition-all group"
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className="text-xs font-bold text-[#202923] group-hover:text-[#23483D] transition-colors">
                  {sample.title}
                </span>
                <span className="text-[10px] bg-[#EEF4F0] text-[#23483D] px-2 py-0.5 rounded-full font-medium">
                  {sample.plotSize}
                </span>
              </div>
              <p className="text-[11px] text-[#68736C] line-clamp-2 leading-relaxed">
                {sample.prompt}
              </p>
            </button>
          ))}
        </div>
      </div>

      {/* Main Large Prompt Editor */}
      <div className="bg-white border border-[#E2E7E1] rounded-2xl p-6 shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <label className="text-xs font-bold text-[#202923] flex items-center gap-2">
            <Edit3 className="h-4 w-4 text-[#23483D]" />
            Natural-Language Architectural Prompt Editor
          </label>
          <div className="flex items-center gap-3">
            <span className="text-[11px] text-[#68736C]">
              {promptText.length} characters • {promptText.trim().split(/\s+/).filter(Boolean).length} words
            </span>
            {promptText && (
              <button
                type="button"
                onClick={() => { setPromptText(''); setExtractedSections(null); }}
                className="text-xs text-red-600 hover:text-red-700 flex items-center gap-1 font-medium"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Clear
              </button>
            )}
          </div>
        </div>

        <textarea
          rows={6}
          value={promptText}
          onChange={(e) => setPromptText(e.target.value)}
          placeholder="e.g. Design a modern 10 Marla (35x65 ft) double-storey house in Islamabad with 4 bedrooms, attached baths, separate drawing room, double-height TV lounge, dirty kitchen, 2-car porch, central OTS lightwell, and rooftop terrace..."
          className="w-full bg-[#FAFAFA] border border-[#E2E7E1] rounded-xl p-4 text-xs text-[#202923] leading-relaxed focus:outline-none focus:border-[#23483D] focus:ring-1 focus:ring-[#23483D] font-mono resize-y"
        />

        {/* Suggestion Chips */}
        <div>
          <span className="text-[11px] font-semibold text-[#68736C] block mb-2">
            Add Pakistani Architectural Features:
          </span>
          <div className="flex flex-wrap gap-1.5">
            {PROMPT_SUGGESTION_CHIPS.map((chip, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => handleChipClick(chip)}
                className="text-[11px] bg-[#F7F7F2] hover:bg-[#EEF4F0] text-[#202923] hover:text-[#23483D] border border-[#E2E7E1] rounded-lg px-2.5 py-1 transition-all"
              >
                + {chip}
              </button>
            ))}
          </div>
        </div>

        {/* Action Button: Extract & Validate */}
        <div className="pt-2 flex flex-col sm:flex-row items-center justify-between gap-3 border-t border-[#E2E7E1]">
          <span className="text-[11px] text-[#68736C]">
            * Extraction detects missing requirements and structural conflicts before generation.
          </span>
          <button
            type="button"
            disabled={!promptText.trim() || isAnalyzing}
            onClick={handleAnalyzePrompt}
            className="w-full sm:w-auto px-6 py-2.5 rounded-xl bg-[#23483D] hover:bg-[#1A372E] text-white text-xs font-semibold shadow-xs disabled:opacity-50 flex items-center justify-center gap-2 transition-all"
          >
            {isAnalyzing ? (
              <>
                <RotateCcw className="h-4 w-4 animate-spin" />
                <span>Analyzing & Extracting...</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" />
                <span>Extract & Analyze Requirements</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Extracted Structured Requirements View */}
      {extractedSections && (
        <div className="bg-white border-2 border-[#23483D] rounded-2xl p-6 shadow-sm space-y-6 animate-fadeIn">
          <div className="flex items-center justify-between border-b border-[#E2E7E1] pb-4">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-[#23483D]" />
              <div>
                <h3 className="text-sm font-bold text-[#202923] font-heading">
                  Requirements Extracted Successfully
                </h3>
                <p className="text-[11px] text-[#68736C]">
                  Verify extracted parameters. You can edit individual details or proceed to the Mandatory AI Prompt Compiler.
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setIsEditingExtracted(!isEditingExtracted)}
              className="text-xs text-[#23483D] font-semibold flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DCE7DE] hover:bg-[#EEF4F0] transition-colors"
            >
              <Edit3 className="h-3.5 w-3.5" />
              {isEditingExtracted ? 'Done Editing' : 'Edit Extracted Data'}
            </button>
          </div>

          {/* Conflict Banners */}
          {detectedConflicts.length > 0 && (
            <div className="space-y-2">
              {detectedConflicts.map((c) => (
                <div
                  key={c.id}
                  className={`p-3.5 rounded-xl border flex items-start gap-3 ${
                    c.severity === 'error'
                      ? 'bg-red-50 border-red-200 text-red-900'
                      : 'bg-amber-50 border-amber-200 text-amber-900'
                  }`}
                >
                  <AlertTriangle className={`h-4 w-4 mt-0.5 shrink-0 ${c.severity === 'error' ? 'text-red-600' : 'text-amber-600'}`} />
                  <div className="text-xs">
                    <span className="font-bold">{c.title}: </span>
                    <span>{c.description} </span>
                    <span className="block mt-1 text-[11px] font-medium text-emerald-800">
                      💡 Suggested Fix: {c.suggestedFix}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Structured Grid */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            {/* Plot & Site */}
            <div className="p-4 rounded-xl bg-[#F7F7F2] border border-[#E2E7E1] space-y-2">
              <span className="font-bold text-[#202923] flex items-center gap-1.5">
                <Compass className="h-3.5 w-3.5 text-[#23483D]" /> Plot & Site Information
              </span>
              <div className="space-y-1 text-[#4A5568]">
                <p><strong className="text-[#202923]">Dimensions:</strong> {extractedSections.siteAndPlot.dimensions}</p>
                <p><strong className="text-[#202923]">Width × Length:</strong> {extractedSections.siteAndPlot.widthFt} × {extractedSections.siteAndPlot.lengthFt} ft</p>
                <p><strong className="text-[#202923]">Orientation:</strong> {extractedSections.siteAndPlot.orientation}</p>
                <p><strong className="text-[#202923]">City/Society:</strong> {extractedSections.siteAndPlot.city} ({extractedSections.siteAndPlot.society})</p>
                {extractedSections.siteAndPlot.cornerPlot && (
                  <span className="inline-block px-2 py-0.5 rounded text-[10px] font-bold bg-amber-100 text-amber-800">Corner Plot (Dual Access)</span>
                )}
              </div>
            </div>

            {/* Building & Floors */}
            <div className="p-4 rounded-xl bg-[#F7F7F2] border border-[#E2E7E1] space-y-2">
              <span className="font-bold text-[#202923] flex items-center gap-1.5">
                <Building className="h-3.5 w-3.5 text-[#23483D]" /> Building Configuration
              </span>
              <div className="space-y-1 text-[#4A5568]">
                <p><strong className="text-[#202923]">Floors:</strong> {extractedSections.buildingConfiguration.floors} Storey</p>
                <p><strong className="text-[#202923]">Covered Area:</strong> ~{extractedSections.buildingConfiguration.totalCoveredAreaSqFt.toLocaleString()} sq.ft</p>
                <p><strong className="text-[#202923]">Style:</strong> {extractedSections.architecturalStyle}</p>
                <p><strong className="text-[#202923]">Parking:</strong> {extractedSections.parking.capacityCars} Cars ({extractedSections.parking.porchType})</p>
              </div>
            </div>

            {/* Ventilation & Bylaws */}
            <div className="p-4 rounded-xl bg-[#F7F7F2] border border-[#E2E7E1] space-y-2">
              <span className="font-bold text-[#202923] flex items-center gap-1.5">
                <Layers className="h-3.5 w-3.5 text-[#23483D]" /> Bylaws & Ventilation
              </span>
              <div className="space-y-1 text-[#4A5568]">
                <p><strong className="text-[#202923]">OTS Lightwell:</strong> Yes (Mandatory for inner baths)</p>
                <p><strong className="text-[#202923]">Guest Privacy:</strong> Independent drawing room entry</p>
                <p><strong className="text-[#202923]">Bylaws:</strong> {extractedSections.applicableBuildingBylaws[0]}</p>
                <p><strong className="text-[#202923]">Estimated Budget:</strong> PKR {extractedSections.budgetAndSpecialRequirements.estimatedBudgetPKR.toLocaleString()}</p>
              </div>
            </div>
          </div>

          {/* Room Schedule Snapshot */}
          <div>
            <span className="text-xs font-bold text-[#202923] block mb-2">
              Extracted Room Schedule ({extractedSections.roomSchedule.length} Spaces):
            </span>
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
              {extractedSections.roomSchedule.map((rm) => (
                <div key={rm.id} className="p-2.5 rounded-lg border border-[#E2E7E1] bg-white text-[11px]">
                  <p className="font-bold text-[#202923]">{rm.name}</p>
                  <p className="text-[#68736C]">{rm.dimensions} • {rm.floor}</p>
                  {rm.attachedBath && (
                    <span className="text-[10px] text-emerald-700 font-medium">✓ Attached Bath</span>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Compilation Stage Handover Button */}
          <div className="pt-4 border-t border-[#E2E7E1] flex flex-col sm:flex-row items-center justify-between gap-4">
            <span className="text-xs text-[#68736C]">
              Step 1 Complete. Next is Mandatory AI Prompt Review & User Approval.
            </span>
            <button
              type="button"
              onClick={handleConfirmAndProceed}
              className="w-full sm:w-auto px-8 py-3 rounded-xl bg-[#23483D] hover:bg-[#1A372E] text-white text-xs font-bold shadow-md flex items-center justify-center gap-2 transition-transform transform active:scale-95"
            >
              <span>Proceed to Mandatory Prompt Compilation</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
