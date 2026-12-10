// Exercise the firmware's lighting task with host registers and a fake RTOS tick.
#include <array>
#include <functional>
#include <stdio.h>
#include <string.h>
#include "../../u64/led_strip.h"

static std::array<uint8_t, 256> keyboard_registers, case_registers;
static int U64_LEDSTRIP_EN, C64_VIC_SPLIT;

#define U64 2
#define C64_IO_LED (reinterpret_cast<uintptr_t>(case_registers.data()))
#define U64II_BLINGBOARD_LEDS (reinterpret_cast<uintptr_t>(keyboard_registers.data()))
#define C64_VOICE_ADSR(index) 0
#define configTICK_RATE_HZ 200
#define pdMS_TO_TICKS(ms) ((ms) * configTICK_RATE_HZ / 1000)
#define configMINIMAL_STACK_SIZE 128
#define PRIO_REALTIME 3

typedef uint32_t TickType_t;
static TickType_t tick;
static TickType_t xTaskGetTickCount() { return tick; }

struct FramesComplete {};
static int frame, frame_count;
static std::function<void(int, TickType_t)> check_frame;
static void (*task)(void *);
static void *task_arg;

static void xTaskCreate(void (*fn)(void *), const char *, int, void *arg, int, void *)
{
    task = fn;
    task_arg = arg;
}

static void vTaskDelay(TickType_t delay)
{
    check_frame(frame++, delay);
    if (frame == frame_count) {
        throw FramesComplete {};
    }
    tick += delay;
}

static const char *sidsel[] = { "SID" };
static const char *fixed_colors[] = { "Color" };
static const char *color_tints[] = { "Tint" };
static const uint8_t tint_factors[] = { 0, 50, 100, 170 };

// Encode the hue arguments so the test can see which position, wheel size and
// phase the task used, independently of the shared HSV conversion.
static RGB hue_index_to_rgb(uint16_t hue, uint16_t wheel)
{
    assert(hue < wheel && (wheel == 24 || wheel == 768));
    return RGB { uint8_t(48 + hue % 16), uint8_t(16 + hue / 16), uint8_t(10 + wheel / 24) };
}

static uint8_t blend(uint8_t channel, uint8_t white)
{
    return channel + ((255 - channel) * white + 127) / 255;
}

static RGB tint_with_white(RGB c, uint8_t white)
{
    return RGB { blend(c.r, white), blend(c.g, white), blend(c.b, white) };
}

#include "../lights.h"

class TestLights : public Lights {
public:
    TestLights(bool keyboard, int mode, int pattern, int tint)
        : Lights(keyboard ? kb_light_group : case_light_group, keyboard ? 1 : 0)
    {
        cfg->set_value(CFG_LED_MODE, mode);
        cfg->set_value(CFG_LED_PATTERN, pattern);
        cfg->set_value(CFG_LED_FIXED_TINT, tint);
    }
};

static void run_effect(bool keyboard, int mode, int pattern, int tint, int count,
                       const std::function<void(int, TickType_t)> &check)
{
    auto &regs = keyboard ? keyboard_registers : case_registers;
    regs.fill(0xFF);
    TestLights lights(keyboard, mode, pattern, tint);
    tick = 0;
    frame = 0;
    frame_count = count;
    check_frame = [&](int current, TickType_t delay) {
        assert(regs[LED_MAP] == 0x40);
        assert(regs[LED_INTENSITY] == (keyboard ? 6 : 25) * 4);
        assert(regs[LED_START] == 0);
        regs[LED_START] = 0xFF;
        check(current, delay);
    };
    try {
        task(task_arg);
    } catch (const FramesComplete &) {
    }
    assert(frame == count);
    check_frame = {};
}

static RGB output_color(int led, bool keyboard)
{
    const auto &regs = keyboard ? keyboard_registers : case_registers;
    int byte = 3 * led;
    if (keyboard) {
        return RGB { regs[byte + 1], regs[byte], regs[byte + 2] };
    }
    return RGB { regs[byte], regs[byte + 1], regs[byte + 2] };
}

static bool equals(RGB a, RGB b)
{
    return a.r == b.r && a.g == b.g && a.b == b.b;
}

static RGB keyboard_background(bool rainbow, int pattern, int led, int frame)
{
    if (!rainbow) {
        return hue_index_to_rgb(3, 24);
    }
    int position = keyboard_ring_position((kb_pattern_t)pattern, led);
    int hue = (frame + 1 + 768 - 4 * position) % 768;
    return tint_with_white(hue_index_to_rgb(hue, 768), 100);
}

static void test_keyboard_rainbow(int pattern)
{
    run_effect(true, 3, pattern, 2, 769, [&](int current, TickType_t delay) {
        assert(delay == 4 && keyboard_registers[LED_STARTADDR] == 0);
        for (int led = 0; led < KB_LEDS; ++led) {
            assert(equals(output_color(led, true), keyboard_background(true, pattern, led, current)));
        }
    });
}

static void test_keyboard_sparkle(bool rainbow, int pattern)
{
    const int fade[] = { 128, 255, 128, 0 };
    int flash = -1;
    int cycles_with_flash = 0;
    run_effect(true, rainbow ? 4 : 7, pattern, 2, 128, [&](int current, TickType_t delay) {
        assert(delay == 4 && keyboard_registers[LED_STARTADDR] == 0);
        int step = current % 4;
        int lit = -1;
        for (int led = 0; led < KB_LEDS; ++led) {
            RGB base = keyboard_background(rainbow, pattern, led, current);
            RGB color = output_color(led, true);
            if (!equals(color, base)) {
                assert(lit == -1);
                assert(equals(color, tint_with_white(base, fade[step])));
                lit = led;
            }
        }
        if (step == 0) {
            flash = lit;
            cycles_with_flash += flash >= 0;
        } else {
            assert(lit == (step == 3 ? -1 : flash));
        }
    });
    assert(cycles_with_flash > 0 && cycles_with_flash < 32);
}

static void test_case_effects(int pattern)
{
    run_effect(false, 3, pattern, 0, 2, [](int current, TickType_t delay) {
        assert(delay == 16);
        int first = case_registers[LED_STARTADDR];
        assert(first == (current == 0 ? 0 : 249));
        assert(equals(output_color(first / 3, false), hue_index_to_rgb(4 * (current + 1), 768)));
    });
    for (int mode : { 4, 5 }) {
        run_effect(false, mode, pattern, 0, 8, [&](int current, TickType_t delay) {
            assert(delay == 16 && case_registers[LED_STARTADDR] == 0);
            int flashes = 0;
            for (int led = 0; led < CASE_LEDS; ++led) {
                int pos = case_ring_position((case_pattern_t)pattern, led);
                int hue = (4 * (current + 1) + 768 - 4 * pos) % 768;
                RGB base = mode == 4 ? hue_index_to_rgb(hue, 768) : hue_index_to_rgb(3, 24);
                RGB color = output_color(led, false);
                if (!equals(color, base)) {
                    assert(equals(color, RGB { 255, 255, 255 }));
                    ++flashes;
                }
            }
            assert(flashes <= 1);
        });
    }
}

int main()
{
    assert(strcmp(kb_modes[5], "Default") == 0 && kb_mode_ids[5] == e_light_default);
    assert(strcmp(kb_modes[6], "Programmatic") == 0 && kb_mode_ids[6] == e_light_programmatic);
    assert(strcmp(kb_modes[7], "Sparkle") == 0 && kb_mode_ids[7] == e_light_sparkle);
    for (int pattern = e_kb_single; pattern <= e_kb_circular; ++pattern) {
        test_keyboard_rainbow(pattern);
        test_keyboard_sparkle(true, pattern);
        test_keyboard_sparkle(false, pattern);
    }
    for (int pattern = e_case_single; pattern <= e_case_outward; ++pattern) {
        test_case_effects(pattern);
    }
    puts("light_effects_test: OK");
}
