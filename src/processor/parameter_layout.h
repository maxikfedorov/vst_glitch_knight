#pragma once

#include <juce_audio_processors/juce_audio_processors.h>
#include "parameter_snapshot.h"

namespace gk
{
/** Builds the final, cleaned APVTS layout (CORE / SYS / ADV). */
juce::AudioProcessorValueTreeState::ParameterLayout createParameterLayout();

/** Reads APVTS raw values into a POD snapshot. Lock-free, no allocation
    (APVTS raw values are std::atomic<float>). Call once per block.
*/
void fillSnapshot (const juce::AudioProcessorValueTreeState& apvts,
                   ParameterSnapshot& out) noexcept;
} // namespace gk
