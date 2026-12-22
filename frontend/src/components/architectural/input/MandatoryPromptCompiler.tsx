import React, { useState } from 'react';
import {
  FileText,
  CheckCircle2,
  AlertTriangle,
  Edit3,
  Save,
  ArrowLeft,
  Sparkles,
  ShieldCheck,
  Compass,
  Building,
  Layers,
  DollarSign,
  Maximize2,
  Check,
  RotateCcw,
  Info,
} from 'lucide-react';
import {
  ArchitecturalPromptSections,
  PromptConflictAlert,
  CompiledArchitecturalPrompt,
} from '../../../types';

interface Props {
  initialData: {
    rawInput: string;
    sections: ArchitecturalPromptSections;
    compiledText: string;
    conflicts: PromptConflictAlert[];
    method: 'prompt' | 'interview';
    interviewAnswers?: Record<string, string>;
  };
  onReturnToInput: () => void;
  onSaveDraft: (draft: CompiledArchitecturalPrompt) => void;
  onApproveAndGenerate: (approvedPrompt: CompiledArchitecturalPrompt) => void;
  isGenerating?: boolean;
}

export const MandatoryPromptCompiler: React.FC<Props> = ({
  initialData,
  onReturnToInput,
  onSaveDraft,
  onApproveAndGenerate,
  isGenerating = false,
}) => {
  const [sections, setSections] = useState<ArchitecturalPromptSections>(initialData.sections);
  const [compiledPromptText, setCompiledPromptText] = useState<string>(() => {
    // Generate complete unified prompt including all 11 required architectural facets
    return generateComprehensivePrompt(initialData.sections, initialData.rawInput);
  });

  const [conflicts, setConflicts] = useState<PromptConflictAlert[]>(initialData.conflicts);
  const [activeEditingSection, setActiveEditingSection] = useState<keyof ArchitecturalPromptSections | 'full_text' | null>(null);
  const [userConfirmedApproval, setUserConfirmedApproval] = useState<boolean>(false);
  const [signoffName, setSignoffName] = useState<string>('Homeowner / Client');
  const [draftSavedToast, setDraftSavedToast] = useState(false);

  // Helper to re-compile prompt text whenever sections are updated
  function generateComprehensivePrompt(s: ArchitecturalPromptSections, raw: string): string {
    return [
      `ARCHITECTURAL DESIGN SPECIFICATION (COMPILED PROMPT):`,
      `1. SITE & PLOT: ${s.siteAndPlot.dimensions}, ${s.siteAndPlot.orientation}, Located in ${s.siteAndPlot.city} (${s.siteAndPlot.society || 'Standard Sector'}), ${s.siteAndPlot.roadDirection || '40ft Road'}. ${s.siteAndPlot.cornerPlot ? 'Corner Plot with dual frontage access.' : 'Mid-block standard plot.'}`,
      `2. BUILDING CONFIGURATION: ${s.buildingConfiguration.floors}-Storey Residential House, Estimated Covered Area: ${s.buildingConfiguration.totalCoveredAreaSqFt} sq.ft, ${s.buildingConfiguration.structureType}. ${s.buildingConfiguration.basementSupported ? 'Includes Basement level.' : 'No basement.'} ${s.buildingConfiguration.mumtyRooftop ? 'Includes Rooftop Mumty Staircase & Overhead Water Tank Tower.' : ''}`,
      `3. FLOOR-WISE REQUIREMENTS: ${s.floorRequirements.map(f => `${f.floorName}: [${f.rooms.join(', ')}]`).join('; ')}.`,
      `4. ROOM SCHEDULE & DIMENSIONS: ${s.roomSchedule.map(r => `${r.name} (${r.dimensions}, ${r.floor}${r.attachedBath ? ', Attached Bath' : ''})`).join(', ')}.`,
      `5. DOORS & WINDOWS: ${s.doorsAndWindows.doorSpecs}; ${s.doorsAndWindows.windowSpecs}; Glazing: ${s.doorsAndWindows.glazingType}. ${s.doorsAndWindows.circulationNotes}.`,
      `6. PRIVACY & CIRCULATION: ${s.privacyAndCirculation.details} (Separate Guest Entry: ${s.privacyAndCirculation.separateGuestAccess ? 'Enforced' : 'Open'}; Servant Access: ${s.privacyAndCirculation.servantAccess ? 'Independent' : 'None'}).`,
      `7. PARKING: ${s.parking.capacityCars}-Car Capacity in ${s.parking.porchType}. ${s.parking.notes || ''}.`,
      `8. VENTILATION & LIGHTING: Central Open-to-Sky (OTS) shafts: ${s.ventilationAndLighting.otsCourtyards ? 'Included' : 'None'}; Cross-ventilation: ${s.ventilationAndLighting.crossVentilation ? 'Enforced' : 'Standard'}. ${s.ventilationAndLighting.naturalLightOrientation}.`,
      `9. ARCHITECTURAL STYLE: ${s.architecturalStyle} aesthetic with localized massing, parapets, and facade proportions.`,
      `10. APPLICABLE BUILDING BYLAWS: Compliance with ${s.applicableBuildingBylaws.join(', ')}.`,
      `11. BUDGET & SPECIAL REQUIREMENTS: Priority: ${s.budgetAndSpecialRequirements.budgetTier.toUpperCase()} (Est. PKR ${s.budgetAndSpecialRequirements.estimatedBudgetPKR.toLocaleString()}). Special notes: ${s.budgetAndSpecialRequirements.specialRequirements || 'Standard residential execution'}.`,
    ].join('\n\n');
  }

  const handleSaveDraft = () => {
    const draft: CompiledArchitecturalPrompt = {
      id: `draft_${Date.now()}`,
      version: 1,
      originalInputMethod: initialData.method,
      originalRawInput: initialData.rawInput,
      interviewAnswersRecord: initialData.interviewAnswers,
      sections,
      compiledPromptText,
      detectedConflicts: conflicts,
      missingRequirements: [],
      isUserApproved: false,
      status: 'draft',
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    onSaveDraft(draft);
    setDraftSavedToast(true);
    setTimeout(() => setDraftSavedToast(false), 3000);
  };

  const handleApproveAndProceed = () => {
    if (!userConfirmedApproval) return;

    const approvedPrompt: CompiledArchitecturalPrompt = {
      id: `prompt_${Date.now()}`,
      version: 1,
      originalInputMethod: initialData.method,
      originalRawInput: initialData.rawInput,
      interviewAnswersRecord: initialData.interviewAnswers,
      sections,
      compiledPromptText,
      detectedConflicts: conflicts,
      missingRequirements: [],
      isUserApproved: true,
      userApprovalTimestamp: new Date().toISOString(),
      approvalSignoffName: signoffName,
      status: 'approved',
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };

    onApproveAndGenerate(approvedPrompt);
  };

  return (
    <div className="space-y-6">
      {/* Top Banner: Mandatory Gate Notice */}
      <div className="bg-[#23483D] text-white rounded-2xl p-6 sm:p-8 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <span className="text-[10px] font-bold uppercase tracking-widest text-emerald-200 bg-[#1A372E] px-3 py-1 rounded-full">
              STAGE 2: MANDATORY ARCHITECTURAL PROMPT COMPILATION & APPROVAL
            </span>
            <h2 className="text-xl font-bold font-heading">
              Final Architectural Design Specification Review
            </h2>
            <p className="text-xs text-stone-200 max-w-2xl leading-relaxed">
              Before the AI generation engine synthesizes the 2D CAD floor plan, 3D solid model, and front elevations, review the compiled 11 architectural requirements below. You can edit any section or the complete text. Explicit client approval is mandatory.
            </p>
          </div>
          <div className="flex items-center gap-2 self-start sm:self-center shrink-0">
            <button
              type="button"
              onClick={handleSaveDraft}
              className="text-xs bg-[#1A372E] hover:bg-[#132A23] text-white font-semibold px-4 py-2.5 rounded-xl border border-emerald-700/50 flex items-center gap-1.5 transition-colors"
            >
              <Save className="h-4 w-4" />
              Save Draft
            </button>
            <button
              type="button"
              onClick={onReturnToInput}
              className="text-xs bg-white text-[#23483D] hover:bg-stone-100 font-semibold px-4 py-2.5 rounded-xl flex items-center gap-1.5 transition-colors"
            >
              <ArrowLeft className="h-4 w-4" />
              Return to {initialData.method === 'interview' ? 'Interview' : 'Prompt'}
            </button>
          </div>
        </div>

        {draftSavedToast && (
          <div className="mt-4 p-2.5 bg-emerald-700/80 border border-emerald-500 text-white text-xs rounded-xl flex items-center gap-2 animate-fadeIn">
            <CheckCircle2 className="h-4 w-4 text-emerald-300" />
            <span>Design prompt draft safely saved to your ArchiCraft session archive!</span>
          </div>
        )}
      </div>

      {/* Conflict Warnings if any */}
      {conflicts.length > 0 && (
        <div className="bg-amber-50 border border-amber-300 rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-amber-900 font-bold text-xs font-heading">
            <AlertTriangle className="h-4 w-4 text-amber-700" />
            <span>Attention: {conflicts.length} Requirement Conflict(s) Detected</span>
          </div>
          <div className="space-y-2">
            {conflicts.map((c) => (
              <div key={c.id} className="text-xs text-amber-950 bg-white/70 p-3 rounded-xl border border-amber-200">
                <span className="font-bold">{c.title}:</span> {c.description}
                <span className="block mt-1 font-semibold text-emerald-800">
                  Recommended Adjustment: {c.suggestedFix}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 11 Section Cards Grid */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-bold text-[#202923] uppercase tracking-wider">
            All 11 Architectural Facets (Structured Breakdown)
          </h3>
          <span className="text-[11px] text-[#68736C]">
            Click any section to inspect or customize
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* 1. Site & Plot */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
                <Compass className="h-4 w-4 text-[#23483D]" />
                1. Site & Plot Information
              </span>
              <span className="text-[10px] bg-[#EEF4F0] text-[#23483D] px-2 py-0.5 rounded font-semibold">
                {sections.siteAndPlot.dimensions}
              </span>
            </div>
            <div className="text-xs text-[#4A5568] space-y-1">
              <p><strong>Dimensions:</strong> {sections.siteAndPlot.widthFt} ft width × {sections.siteAndPlot.lengthFt} ft depth</p>
              <p><strong>Orientation:</strong> {sections.siteAndPlot.orientation} • {sections.siteAndPlot.roadDirection}</p>
              <p><strong>City / Society:</strong> {sections.siteAndPlot.city} ({sections.siteAndPlot.society || 'Standard'})</p>
              <p><strong>Corner Plot:</strong> {sections.siteAndPlot.cornerPlot ? 'Yes (Dual Road Access)' : 'No (Standard Single Frontage)'}</p>
            </div>
          </div>

          {/* 2. Building Configuration */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
                <Building className="h-4 w-4 text-[#23483D]" />
                2. Building Configuration
              </span>
              <span className="text-[10px] bg-[#EEF4F0] text-[#23483D] px-2 py-0.5 rounded font-semibold">
                {sections.buildingConfiguration.floors} Storey
              </span>
            </div>
            <div className="text-xs text-[#4A5568] space-y-1">
              <p><strong>Storeys:</strong> {sections.buildingConfiguration.floors} Floors {sections.buildingConfiguration.basementSupported ? '+ Basement' : ''}</p>
              <p><strong>Covered Area:</strong> ~{sections.buildingConfiguration.totalCoveredAreaSqFt.toLocaleString()} sq.ft</p>
              <p><strong>Structural Type:</strong> {sections.buildingConfiguration.structureType}</p>
              <p><strong>Rooftop Mumty:</strong> {sections.buildingConfiguration.mumtyRooftop ? 'Included (Overhead Tank Access)' : 'None'}</p>
            </div>
          </div>

          {/* 3. Floor-Wise Requirements */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2">
            <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
              <Layers className="h-4 w-4 text-[#23483D]" />
              3. Floor-Wise Requirements
            </span>
            <div className="text-xs text-[#4A5568] space-y-1.5">
              {sections.floorRequirements.map((f, i) => (
                <div key={i} className="bg-[#F7F7F2] p-2 rounded-lg">
                  <span className="font-bold text-[#202923]">{f.floorName}:</span>{' '}
                  <span>{f.rooms.join(', ')}</span>
                </div>
              ))}
            </div>
          </div>

          {/* 4. Room Schedule & Dimensions */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2">
            <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
              <Maximize2 className="h-4 w-4 text-[#23483D]" />
              4. Room Names & Exact Dimensions
            </span>
            <div className="text-xs text-[#4A5568] space-y-1 max-h-32 overflow-y-auto pr-1">
              {sections.roomSchedule.map((r) => (
                <div key={r.id} className="flex items-center justify-between py-0.5 border-b border-[#F0F2EE]">
                  <span className="font-semibold text-[#202923]">{r.name}</span>
                  <span className="text-[#68736C]">{r.dimensions} ({r.floor})</span>
                </div>
              ))}
            </div>
          </div>

          {/* 5. Doors & Windows */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2">
            <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
              <FileText className="h-4 w-4 text-[#23483D]" />
              5. Door & Window Specifications
            </span>
            <div className="text-xs text-[#4A5568] space-y-1">
              <p><strong>Doors:</strong> {sections.doorsAndWindows.doorSpecs}</p>
              <p><strong>Windows:</strong> {sections.doorsAndWindows.windowSpecs}</p>
              <p><strong>Circulation:</strong> {sections.doorsAndWindows.circulationNotes}</p>
            </div>
          </div>

          {/* 6. Privacy & Circulation */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2">
            <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-[#23483D]" />
              6. Privacy & Circulation
            </span>
            <div className="text-xs text-[#4A5568] space-y-1">
              <p><strong>Guest Separation:</strong> {sections.privacyAndCirculation.separateGuestAccess ? 'Enforced (Dedicated Drawing Porch Entry)' : 'Standard'}</p>
              <p><strong>Servant Circulation:</strong> {sections.privacyAndCirculation.servantAccess ? 'Independent side / rear access' : 'Shared internal'}</p>
              <p><strong>Family Shielding:</strong> {sections.privacyAndCirculation.familyPrivacyShield ? 'Visual baffle between foyer and lounge' : 'Open'}</p>
            </div>
          </div>

          {/* 7. Parking */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2">
            <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
              <Building className="h-4 w-4 text-[#23483D]" />
              7. Parking Accommodation
            </span>
            <div className="text-xs text-[#4A5568] space-y-1">
              <p><strong>Capacity:</strong> {sections.parking.capacityCars} Vehicles</p>
              <p><strong>Porch Format:</strong> {sections.parking.porchType}</p>
              <p><strong>Turning Radius:</strong> {sections.parking.notes || 'Full clearance from boundary wall gate'}</p>
            </div>
          </div>

          {/* 8. Ventilation & Lighting */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2">
            <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-[#23483D]" />
              8. Ventilation & Daylighting
            </span>
            <div className="text-xs text-[#4A5568] space-y-1">
              <p><strong>Open-to-Sky (OTS):</strong> {sections.ventilationAndLighting.otsCourtyards ? 'Central courtyard lightwell' : 'Rear setback'}</p>
              <p><strong>Cross Ventilation:</strong> {sections.ventilationAndLighting.crossVentilation ? 'Enforced across TV lounge & bedrooms' : 'Standard'}</p>
              <p><strong>Orientation:</strong> {sections.ventilationAndLighting.naturalLightOrientation}</p>
            </div>
          </div>

          {/* 9. Style */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2">
            <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
              <Layers className="h-4 w-4 text-[#23483D]" />
              9. Architectural Style
            </span>
            <div className="text-xs text-[#4A5568] space-y-1">
              <p><strong>Aesthetic Category:</strong> <span className="font-bold text-[#23483D]">{sections.architecturalStyle}</span></p>
              <p><strong>Facade Features:</strong> Floating horizontal cantilevers, aluminum louvers, textured exterior stone accents.</p>
            </div>
          </div>

          {/* 10. Applicable Bylaws */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2">
            <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
              <FileText className="h-4 w-4 text-[#23483D]" />
              10. Applicable Building Constraints
            </span>
            <div className="text-xs text-[#4A5568] space-y-1">
              {sections.applicableBuildingBylaws.map((by, idx) => (
                <p key={idx}>• {by}</p>
              ))}
            </div>
          </div>

          {/* 11. Budget & Special */}
          <div className="p-4 bg-white border border-[#E2E7E1] rounded-2xl shadow-xs space-y-2 md:col-span-2">
            <span className="text-xs font-bold text-[#202923] flex items-center gap-2">
              <DollarSign className="h-4 w-4 text-[#23483D]" />
              11. Budget & Special Requirements
            </span>
            <div className="text-xs text-[#4A5568] grid grid-cols-1 sm:grid-cols-2 gap-2">
              <p><strong>Budget Priority:</strong> {sections.budgetAndSpecialRequirements.budgetTier.toUpperCase()}</p>
              <p><strong>Estimated Construction:</strong> PKR {sections.budgetAndSpecialRequirements.estimatedBudgetPKR.toLocaleString()}</p>
              <p className="sm:col-span-2"><strong>Special Directives:</strong> {sections.budgetAndSpecialRequirements.specialRequirements}</p>
            </div>
          </div>
        </div>
      </div>

      {/* Editable Unified Text Area */}
      <div className="bg-white border border-[#E2E7E1] rounded-2xl p-6 shadow-xs space-y-3">
        <div className="flex items-center justify-between">
          <label className="text-xs font-bold text-[#202923] flex items-center gap-2">
            <Edit3 className="h-4 w-4 text-[#23483D]" />
            Complete Compiled Architectural Design Prompt (Editable)
          </label>
          <span className="text-[11px] text-[#68736C]">
            Backend synthesizes this exact text string
          </span>
        </div>
        <textarea
          rows={8}
          value={compiledPromptText}
          onChange={(e) => setCompiledPromptText(e.target.value)}
          className="w-full bg-[#FAFAFA] border border-[#E2E7E1] rounded-xl p-4 text-xs text-[#202923] font-mono leading-relaxed focus:outline-none focus:border-[#23483D]"
        />
      </div>

      {/* Mandatory User Approval Checkbox & Signoff */}
      <div className="bg-[#F7F7F2] border-2 border-[#23483D] rounded-2xl p-6 shadow-sm space-y-5">
        <div className="flex items-start gap-3">
          <input
            id="approval_checkbox"
            type="checkbox"
            checked={userConfirmedApproval}
            onChange={(e) => setUserConfirmedApproval(e.target.checked)}
            className="mt-1 h-5 w-5 rounded border-stone-300 text-[#23483D] focus:ring-[#23483D] cursor-pointer"
          />
          <label htmlFor="approval_checkbox" className="text-xs text-[#202923] leading-relaxed cursor-pointer">
            <strong className="block text-sm font-bold text-[#202923] mb-1">
              Mandatory Client Approval & Verification
            </strong>
            I hereby certify that I have thoroughly inspected the 11 architectural facets above. The plot dimensions, room counts, bathroom configurations, kitchen layout, and parking requirements match my intended residence. I authorize the ArchiCraft AI Studio to proceed with procedural architectural generation.
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-3 border-t border-[#E2E7E1] text-xs">
          <div>
            <label className="block text-[11px] font-semibold text-[#68736C] mb-1">
              Client / Approver Name
            </label>
            <input
              type="text"
              value={signoffName}
              onChange={(e) => setSignoffName(e.target.value)}
              className="w-full bg-white border border-[#E2E7E1] rounded-xl px-3.5 py-2 text-xs text-[#202923] focus:outline-none focus:border-[#23483D]"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-[#68736C] mb-1">
              Approval Timestamp
            </label>
            <div className="bg-white border border-[#E2E7E1] rounded-xl px-3.5 py-2 text-xs text-[#68736C]">
              {new Date().toLocaleString()} (Auto-Recorded)
            </div>
          </div>
        </div>

        {/* Action Button: Submit Approved Prompt */}
        <div className="pt-3 border-t border-[#E2E7E1] flex flex-col sm:flex-row items-center justify-between gap-4">
          <p className="text-[11px] text-[#68736C]">
            * Generation takes ~10-15 seconds and generates 2D CAD floor plans, elevations, and 3D geometry.
          </p>
          <button
            type="button"
            disabled={!userConfirmedApproval || isGenerating}
            onClick={handleApproveAndProceed}
            className="w-full sm:w-auto px-8 py-3.5 rounded-xl bg-[#23483D] hover:bg-[#1A372E] text-white text-xs font-bold shadow-md disabled:opacity-40 flex items-center justify-center gap-2 transition-transform transform active:scale-95"
          >
            {isGenerating ? (
              <>
                <RotateCcw className="h-4 w-4 animate-spin" />
                <span>Synthesizing Architectural Geometry...</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" />
                <span>Submit Approved Prompt to AI Generation Engine</span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
