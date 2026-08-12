/* Connect mqtt_publish_qos1() to an STM32 LwIP/MQTT, W5500 or AT driver. */
#include <stdio.h>
#include <string.h>

#define DEVICE_ID "stm32-lab-01"
#define MQTT_TOPIC "power/" DEVICE_ID "/telemetry"

typedef struct {
    float voltage;
    float current;
    float active_power;
    float power_factor;
    float frequency;
    float energy_kwh;
    float temperature;
} power_sample_t;

extern int mqtt_publish_qos1(const char *topic, const char *payload);

int power_platform_publish(const power_sample_t *sample, const char *utc_iso8601)
{
    char payload[512];
    int length = snprintf(
        payload, sizeof(payload),
        "{\"device_id\":\"%s\",\"timestamp\":\"%s\","
        "\"voltage\":%.2f,\"current\":%.3f,\"active_power\":%.2f,"
        "\"power_factor\":%.3f,\"frequency\":%.3f,"
        "\"energy_kwh\":%.5f,\"temperature\":%.2f,"
        "\"metadata\":{\"source\":\"stm32\",\"firmware\":\"0.1.0\"}}",
        DEVICE_ID, utc_iso8601, sample->voltage, sample->current,
        sample->active_power, sample->power_factor, sample->frequency,
        sample->energy_kwh, sample->temperature
    );
    if (length < 0 || (size_t)length >= sizeof(payload)) {
        return -1;
    }
    return mqtt_publish_qos1(MQTT_TOPIC, payload);
}

