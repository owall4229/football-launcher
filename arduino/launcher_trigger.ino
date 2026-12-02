// Football launcher trigger
// Receives 'T' over Serial and opens solenoid for a short pulse

const int solenoidPin = 9;  // Connect MOSFET/relay gate to D9
unsigned long pulseMs = 90; // Adjust this to your valve (50–150 ms typical)

void setup() {
  Serial.begin(115200);
  pinMode(solenoidPin, OUTPUT);
  digitalWrite(solenoidPin, LOW); // Solenoid closed (normally closed)
}

void loop() {
  if (Serial.available() > 0) {
    char c = Serial.read();
    if (c == 'T') {
      // Fire solenoid
      digitalWrite(solenoidPin, HIGH);
      delay(pulseMs);
      digitalWrite(solenoidPin, LOW);
      // Echo back (optional, helps debugging)
      Serial.println("FIRED");
    }
  }
}