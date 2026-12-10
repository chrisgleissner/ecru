#ifndef LIGHT_EFFECTS_TEST_CONFIG_H
#define LIGHT_EFFECTS_TEST_CONFIG_H

#include <assert.h>
#include <stdint.h>

enum { CFG_TYPE_END, CFG_TYPE_ENUM, CFG_TYPE_VALUE };
#define GROUP_NAME_LEDS "LED Lighting"
#define SORT_ORDER_CFG_LEDS 140

struct t_cfg_definition {
    int id, type;
    const char *name, *format;
    const char **choices;
    int min, max, def;
};

struct ConfigStore;

struct ConfigItem {
    ConfigStore *store;

    static ConfigItem *heading(const char *) { return nullptr; }
    static ConfigItem *separator() { return nullptr; }
    ConfigItem *set_item_altname(const char *) { return this; }
    void setEnabled(bool) {}
};

class ConfigStore {
    t_cfg_definition *definitions;
    void *object;
    ConfigItem item { this };
    int values[256] {};

public:
    void init(t_cfg_definition *items, void *owner)
    {
        definitions = items;
        object = owner;
        for (auto *d = items; d->type != CFG_TYPE_END; ++d) {
            values[d->id] = d->def;
        }
    }

    void set_value(int id, int value)
    {
        auto *d = definitions;
        while (d->type != CFG_TYPE_END && d->id != id) {
            ++d;
        }
        assert(d->type != CFG_TYPE_END && value >= d->min && value <= d->max);
        values[id] = value;
    }

    int get_value(int id) const { return values[id]; }
    ConfigItem *find_item(int) { return &item; }
    void *get_first_object() { return object; }
    void set_need_effectuate() {}
    void effectuate() {}
    void set_sort_order(int) {}
    void set_change_hook(int, int (*)(ConfigItem *)) {}
    void hide() {}
};

class ConfigurableObject {
    ConfigStore store;

protected:
    ConfigStore *cfg = &store;

    void register_store(uint32_t, const char *, t_cfg_definition *items) { store.init(items, this); }
    void effectuate_registered_settings() { effectuate_settings(); }
    virtual void effectuate_settings() = 0;
};

struct ConfigGroup {
    void append(ConfigItem *) {}
};

struct ConfigGroupCollection {
    static ConfigGroup *getGroup(const char *, int)
    {
        static ConfigGroup group;
        return &group;
    }
};

#endif
