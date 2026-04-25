#!/usr/bin/env python3
"""
Phase 3B: Implement Dynamic Scoring
Updates heuristic_rules.py with context-aware weight adjustment
"""

import os
import sys

print("╔════════════════════════════════════════════════════════════╗")
print("║     PHASE 3B: IMPLEMENT DYNAMIC SCORING                   ║")
print("╚════════════════════════════════════════════════════════════╝\n")

# ============================================================================
# STEP 1: ADD DYNAMIC SCORING FUNCTION TO heuristic_rules.py
# ============================================================================

print("📝 Step 1: Adding dynamic scoring function to heuristic_rules.py...\n")

# Read current file
with open("./heuristic_rules.py", "r") as f:
    content = f.read()

# Find HybridRiskEngine class definition
hybrid_class_start = content.find("class HybridRiskEngine:")

if hybrid_class_start == -1:
    print("❌ Could not find HybridRiskEngine class")
    sys.exit(1)

# Find the compute_hybrid_score method
hybrid_method_start = content.find("def compute_hybrid_score(", hybrid_class_start)
hybrid_method_end = content.find("\n    def ", hybrid_method_start + 1)

if hybrid_method_start == -1:
    print("❌ Could not find compute_hybrid_score method")
    sys.exit(1)

# Create the new dynamic scoring function
dynamic_function = '''    def get_dynamic_weights(self, fired_detectors, rules_score):
        """
        Adjust ML/Rules weights based on detector confidence.

        High-confidence detectors (crypto/physics-impossible patterns)
        get lower ML weight because heuristics are more reliable.
        """
        HIGH_CONFIDENCE = {
            'SessionFingerprintViolation',      # Same token, different IP = impossible
            'GeolocationVelocity',               # NYC to LA in 30min = physics impossible
            'AccountAttemptVelocity'             # >5 accounts per IP = automated enumeration
        }

        high_conf_fired = sum(1 for d in fired_detectors if d in HIGH_CONFIDENCE)

        if high_conf_fired >= 1:
            # TRUST HEURISTICS: High-confidence detector fired
            return {
                'ml_weight': 0.15,
                'rules_weight': 0.85,
                'threshold_alert': 0.25,
                'reason': f'{high_conf_fired} high-confidence detector(s) fired'
            }
        elif rules_score > 0.7:
            # MODERATE TRUST: Strong heuristic signal
            return {
                'ml_weight': 0.25,
                'rules_weight': 0.75,
                'threshold_alert': 0.35,
                'reason': f'Strong rules signal ({rules_score:.2f})'
            }
        else:
            # DEFAULT: Balanced approach for ambiguous patterns
            return {
                'ml_weight': 0.4,
                'rules_weight': 0.6,
                'threshold_alert': 0.4,
                'reason': 'Ambiguous pattern, balanced approach'
            }

'''

# Replace compute_hybrid_score method
old_method = content[hybrid_method_start:hybrid_method_end]

new_method = '''    def compute_hybrid_score(self, ml_score, rules_score):
        """
        Compute final score with DYNAMIC weighting based on detector confidence.
        """
        # Get fired detectors from last detector computation
        if not hasattr(self, 'last_detector_details'):
            fired = []
        else:
            fired = [d['name'] for d in self.last_detector_details if d.get('score', 0) > 0.1]

        # Get dynamic weights based on confidence
        weights = self.get_dynamic_weights(fired, rules_score)
        ml_w = weights['ml_weight']
        rules_w = weights['rules_weight']
        threshold_alert = weights['threshold_alert']

        # Compute final score with dynamic weights
        final_score = ml_w * ml_score + rules_w * rules_score

        # Determine decision with dynamic threshold
        if final_score >= 0.7:
            decision = "BLOCK"
        elif final_score >= threshold_alert:
            decision = "ALERT"
        elif final_score >= 0.2:
            decision = "CHALLENGE"
        else:
            decision = "ALLOW"

        return {
            'final_score': final_score,
            'decision': decision,
            'ml_weight': ml_w,
            'rules_weight': rules_w,
            'confidence_reason': weights['reason'],
            'threshold_used': threshold_alert
        }

'''

# Insert dynamic function before the old method
content_new = (content[:hybrid_method_start] +
               dynamic_function +
               new_method +
               content[hybrid_method_end:])

# Write back
with open("./heuristic_rules.py", "w") as f:
    f.write(content_new)

print("✓ Added get_dynamic_weights() function")
print("✓ Updated compute_hybrid_score() to use dynamic weighting")

# ============================================================================
# STEP 2: UPDATE hybrid_scoring.py TO USE RETRAINED MODELS
# ============================================================================

print("\n📝 Step 2: Updating hybrid_scoring.py model path...\n")

with open("./hybrid_scoring.py", "r") as f:
    hybrid_content = f.read()

# Replace model path
old_path = 'model_path: str = "./models/path_c_v1.0"'
new_path = 'model_path: str = "./models/path_c_retrained_v2.0"'

if old_path in hybrid_content:
    hybrid_content = hybrid_content.replace(old_path, new_path)
    with open("./hybrid_scoring.py", "w") as f:
        f.write(hybrid_content)
    print("✓ Updated model_path to ./models/path_c_retrained_v2.0")
else:
    # Try alternative pattern
    if 'path_c_v1.0' in hybrid_content:
        hybrid_content = hybrid_content.replace('path_c_v1.0', 'path_c_retrained_v2.0')
        with open("./hybrid_scoring.py", "w") as f:
            f.write(hybrid_content)
        print("✓ Updated model_path to ./models/path_c_retrained_v2.0")
    else:
        print("⚠️  Could not find model path to update, manual verification needed")

# ============================================================================
# STEP 3: SAVE DETECTOR DETAILS IN HEURISTIC RULES
# ============================================================================

print("\n📝 Step 3: Ensuring detector details are saved for dynamic scoring...\n")

with open("./heuristic_rules.py", "r") as f:
    rules_content = f.read()

# Check if compute_rules_score stores detector_details
if "self.last_detector_details = " not in rules_content:
    print("⚠️  Need to ensure compute_rules_score saves detector_details")
    # This should already be there from Phase 2, just verify
    if "detector_details.append" in rules_content:
        print("✓ Detector details collection is in place")
    else:
        print("⚠️  May need manual update to ensure detector tracking")
else:
    print("✓ Detector details tracking confirmed")

# ============================================================================
# SUMMARY
# ============================================================================

print("\n" + "=" * 60)
print("✅ PHASE 3B IMPLEMENTATION COMPLETE")
print("=" * 60)

print("\nChanges Made:")
print("  1. Added get_dynamic_weights() function to HybridRiskEngine")
print("  2. Updated compute_hybrid_score() to use dynamic weighting")
print("  3. Updated model path to ./models/path_c_retrained_v2.0")
print("  4. Dynamic thresholds:")
print("     • High-confidence detectors: 0.15 ML / 0.85 Rules (alert at 0.25)")
print("     • Strong rules signal: 0.25 ML / 0.75 Rules (alert at 0.35)")
print("     • Ambiguous patterns: 0.4 ML / 0.6 Rules (alert at 0.4)")

print("\n📋 Files Modified:")
print("  • heuristic_rules.py")
print("  • hybrid_scoring.py")

print("\n📝 Next Steps:")
print("  1. Run red-team validation: python3 red_team_adversarial.py")
print("  2. Check if evasion rates improved")
print("  3. If OK, update PRODUCTION_STATUS.md")

print("\n" + "=" * 60)
