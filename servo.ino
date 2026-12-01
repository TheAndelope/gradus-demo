#include <ESP32Servo.h>   // Library Manager: "ESP32Servo"
#include <BLEDevice.h>    // built into the ESP32 board package
#include <BLEServer.h>

#define SERVICE_UUID "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
#define COMMAND_UUID "6e400002-b5a3-f393-e0a9-e50e24dcca9e"

const int NUM_SERVOS = 4;
const int SERVO_PINS[NUM_SERVOS] = {18, 19, 22, 23};  // servo 1, 2, 3, 4
const int LED_PIN = 2;      // onboard LED: on = program is running
const int MIN_US = 500;     // 0 deg
const int MAX_US = 2500;    // 270 deg
const int MAX_DEG = 270;
const int START_DEG = 135;  // middle, where every servo starts
const int STEP_MS = 5;      // time per degree (bigger = slower)

Servo servos[NUM_SERVOS];
int currentDeg[NUM_SERVOS];
volatile int targetDeg[NUM_SERVOS];

void moveTo(int i, int deg) {
  servos[i].writeMicroseconds(map(deg, 0, MAX_DEG, MIN_US, MAX_US));
}

// Command format is "servo:angle", for example "2:90"
void handleCommand(const char *command) {
  int number, deg;
  if (sscanf(command, "%d:%d", &number, &deg) != 2 ||
      number < 1 || number > NUM_SERVOS) {
    Serial.printf("Bad command: %s\n", command);
    return;
  }
  deg = constrain(deg, 0, MAX_DEG);
  targetDeg[number - 1] = deg;
  Serial.printf("Servo %d -> %d\n", number, deg);
}

class CommandCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic *characteristic) override {
    String value = characteristic->getValue().c_str();
    handleCommand(value.c_str());
  }
};

class ServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer *server) override {
    Serial.println("Bluetooth connected");
  }
  void onDisconnect(BLEServer *server) override {
    Serial.println("Bluetooth disconnected");
    BLEDevice::startAdvertising();   // allow reconnecting
  }
};

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, HIGH);

  for (int i = 0; i < NUM_SERVOS; i++) {
    currentDeg[i] = START_DEG;
    targetDeg[i] = START_DEG;
    servos[i].setPeriodHertz(50);
    servos[i].attach(SERVO_PINS[i], MIN_US, MAX_US);
    moveTo(i, START_DEG);
    delay(700);   // one at a time, to spread out the power surge
  }

  BLEDevice::init("ESP32-Servos");
  BLEServer *server = BLEDevice::createServer();
  server->setCallbacks(new ServerCallbacks());

  BLEService *service = server->createService(SERVICE_UUID);
  BLECharacteristic *commandChar = service->createCharacteristic(
      COMMAND_UUID,
      BLECharacteristic::PROPERTY_WRITE | BLECharacteristic::PROPERTY_WRITE_NR);
  commandChar->setCallbacks(new CommandCallbacks());
  service->start();

  BLEAdvertising *advertising = BLEDevice::getAdvertising();
  advertising->addServiceUUID(SERVICE_UUID);
  advertising->setScanResponse(true);
  BLEDevice::startAdvertising();

  Serial.println("Ready: connect to ESP32-Servos");
}

void loop() {
  // You can also type commands such as 1:90 into Serial Monitor
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.length() > 0) handleCommand(line.c_str());
  }

  // Move each servo one degree at a time toward its target
  for (int i = 0; i < NUM_SERVOS; i++) {
    int target = targetDeg[i];
    if (currentDeg[i] == target) continue;
    currentDeg[i] += (target > currentDeg[i]) ? 1 : -1;
    moveTo(i, currentDeg[i]);
  }
  delay(STEP_MS);
}
