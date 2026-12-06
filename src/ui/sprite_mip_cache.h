#pragma once

#include <juce_graphics/juce_graphics.h>
#include <map>
#include <vector>

namespace gk
{
/** Progressive half-resolution sprite cache.

    Every raster sprite is decoded once from the embedded binary data and then
    pre-scaled to the discrete mip ladder (64 / 96 / 128 / 160 / 192 / 256 px).
    ``paint()`` only ever blits a cached image near 1:1, which removes the moire
    and shimmer that direct 1024 -> 80 px downscaling causes on HiDPI screens.
    Levels are rebuilt on the message thread via ``triggerAsyncUpdate()`` -
    never inside ``paint()``.
*/
class SpriteMipCache : private juce::AsyncUpdater
{
public:
    SpriteMipCache();
    ~SpriteMipCache() override;

    void loadAll();

    /** Chooses a mip level >= targetPx * pixelScale * oversample.
        Use oversample = 2.0 for rotated/scaled sprites so the software
        renderer always downsamples (never upsamples) in paint(). */
    juce::Image get (const juce::String& assetName, float targetPx,
                     float pixelScale = 1.0f, float oversample = 1.0f) const;

    /** Raw decoded source image (no mip level).  Used as a synchronous
        first-frame fallback so a missing/short mip ladder can never blank a
        sprite on the very first paint or at an unusual DPI. */
    juce::Image getSource (const juce::String& assetName) const;

    bool contains (const juce::String& assetName) const;
    float sourceSize (const juce::String& assetName) const;

    /** Rebuilds every level for the requested pixel scale (message thread). */
    void refreshForScale (float pixelScale);

private:
    struct Entry
    {
        juce::Image source;
        std::vector<std::pair<int, juce::Image>> levels;
    };

    void handleAsyncUpdate() override;
    void buildLevels (Entry&) const;

    std::map<juce::String, Entry> entries;
    float lastScale = 0.0f;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (SpriteMipCache)
};
} // namespace gk
