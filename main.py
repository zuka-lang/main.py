import pyaudio
import wave
import numpy as np
import sounddevice as sd
import threading
import time
import os
from datetime import datetime
from scipy.io import wavfile

class BluetoothHeadsetRecorder:
    def __init__(self):
        self.recording = False
        self.frames = []
        self.sample_rate = 44100  # CD ხარისხი
        self.chunk_size = 1024
        self.format = pyaudio.paInt16
        self.channels = 2  # სტერეო
        
        # დირექტორიის შექმნა ჩანაწერებისთვის
        self.output_dir = "bluetooth_recordings"
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
        
        # ჩაწერის სტატისტიკა
        self.recording_duration = 0
        self.total_recordings = 0
        
        print("=" * 50)
        print("🎧 BLUETOOTH HEADSET RECORDER")
        print("=" * 50)
        print(f"ჩანაწერები შეინახება: {os.path.abspath(self.output_dir)}")
        print("=" * 50)
    
    def list_audio_devices(self):
        """აჩვენებს ყველა ავდიო მოწყობილობას"""
        p = pyaudio.PyAudio()
        
        print("\n🔍 ავდიო მოწყობილობები:")
        print("-" * 50)
        
        for i in range(p.get_device_count()):
            device_info = p.get_device_info_by_index(i)
            
            # მოძებნეთ ბლუთუზ მოწყობილობები
            device_name = device_info['name'].lower()
            is_bluetooth = any(keyword in device_name for keyword in 
                             ['bluetooth', 'bt', 'headset', 'headphones'])
            
            device_type = "🎧 BLUETOOTH" if is_bluetooth else "🔊 REGULAR"
            
            print(f"{device_type} [{i}]: {device_info['name']}")
            print(f"   Input Channels: {device_info['maxInputChannels']}")
            print(f"   Default Sample Rate: {device_info['defaultSampleRate']}")
            print()
        
        p.terminate()
    
    def find_bluetooth_device(self):
        """ეძებს ბლუთუზ მოწყობილობებს"""
        p = pyaudio.PyAudio()
        bluetooth_devices = []
        
        for i in range(p.get_device_count()):
            device_info = p.get_device_info_by_index(i)
            device_name = device_info['name'].lower()
            
            # მოძებნეთ ბლუთუზ მოწყობილობები
            if ('bluetooth' in device_name or 
                'bt' in device_name or 
                'headset' in device_name):
                
                if device_info['maxInputChannels'] > 0:
                    bluetooth_devices.append({
                        'index': i,
                        'name': device_info['name'],
                        'channels': device_info['maxInputChannels'],
                        'sample_rate': int(device_info['defaultSampleRate'])
                    })
        
        p.terminate()
        return bluetooth_devices
    
    def start_recording(self, device_index=None):
        """იწყებს ჩაწერას"""
        if self.recording:
            print("⏺️ ჩაწერა უკვე მიმდინარეობს!")
            return
        
        self.recording = True
        self.frames = []
        self.recording_start_time = time.time()
        
        # ჩაწერის თრედი
        recording_thread = threading.Thread(
            target=self._record_audio,
            args=(device_index,)
        )
        recording_thread.start()
        
        print(f"🎤 ჩაწერა დაიწყო: {datetime.now().strftime('%H:%M:%S')}")
        print("შეაჩერეთ Ctrl+C-ით")
        
        # დროის მონიტორინგი
        monitor_thread = threading.Thread(target=self._monitor_recording)
        monitor_thread.start()
    
    def _record_audio(self, device_index):
        """ავდიოს ჩაწერის ძირითადი ფუნქცია"""
        p = pyaudio.PyAudio()
        
        try:
            stream = p.open(
                format=self.format,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=self.chunk_size
            )
            
            print("🎧 მიკროფონი მზადაა...")
            
            while self.recording:
                data = stream.read(self.chunk_size)
                self.frames.append(data)
                
                # ყოველ 1000 ჩანკზე შეამოწმეთ ხმის დონე
                if len(self.frames) % 1000 == 0:
                    self._check_audio_level(data)
            
            stream.stop_stream()
            stream.close()
            
        except Exception as e:
            print(f"❌ შეცდომა ჩაწერისას: {e}")
        finally:
            p.terminate()
    
    def _check_audio_level(self, audio_data):
        """ამოწმებს აუდიო დონეს"""
        audio_array = np.frombuffer(audio_data, dtype=np.int16)
        
        if len(audio_array) > 0:
            rms = np.sqrt(np.mean(audio_array**2))
            if rms < 100:  # ძალიან დაბალი ხმა
                print("⚠️  ხმის დონე დაბალია - შეამოწმეთ კავშირი")
    
    def _monitor_recording(self):
        """მონიტორებს ჩაწერის დროს"""
        while self.recording:
            elapsed = time.time() - self.recording_start_time
            hours = int(elapsed // 3600)
            minutes = int((elapsed % 3600) // 60)
            seconds = int(elapsed % 60)
            
            print(f"\r⏱️  ჩაწერის დრო: {hours:02d}:{minutes:02d}:{seconds:02d}", end="")
            time.sleep(1)
    
    def stop_recording(self, auto_save=True):
        """აჩერებს ჩაწერას"""
        if not self.recording:
            print("⏹️  ჩაწერა არ მიმდინარეობს!")
            return
        
        self.recording = False
        self.recording_duration = time.time() - self.recording_start_time
        
        print(f"\n⏹️  ჩაწერა შეჩერდა: {datetime.now().strftime('%H:%M:%S')}")
        print(f"⏱️  ჯამური დრო: {self.recording_duration:.2f} წამი")
        print(f"📊 ჩანაწერის ზომა: {len(self.frames)} ჩანკი")
        
        if auto_save and len(self.frames) > 0:
            self.save_recording()
    
    def save_recording(self, filename=None):
        """შენახვა WAV ფაილად"""
        if not self.frames:
            print("❌ არ არის ჩანაწერი შესანახად!")
            return
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"recording_{timestamp}.wav"
        
        filepath = os.path.join(self.output_dir, filename)
        
        try:
            # შექმენით WAV ფაილი
            wf = wave.open(filepath, 'wb')
            wf.setnchannels(self.channels)
            wf.setsampwidth(pyaudio.PyAudio().get_sample_size(self.format))
            wf.setframerate(self.sample_rate)
            wf.writeframes(b''.join(self.frames))
            wf.close()
            
            self.total_recordings += 1
            
            print(f"✅ ჩანაწერი შენახულია: {filepath}")
            print(f"📁 საერთო ჩანაწერები: {self.total_recordings}")
            
            # აჩვენეთ ფაილის ინფორმაცია
            self._show_file_info(filepath)
            
        except Exception as e:
            print(f"❌ შეცდომა შენახვისას: {e}")
    
    def _show_file_info(self, filepath):
        """აჩვენებს ფაილის ინფორმაციას"""
        try:
            samplerate, data = wavfile.read(filepath)
            duration = len(data) / samplerate
            
            print(f"📊 ფაილის ინფორმაცია:")
            print(f"   • ხანგრძლივობა: {duration:.2f} წამი")
            print(f"   • სემპლის სიჩქარე: {samplerate} Hz")
            print(f"   • არხების რაოდენობა: {data.shape[1] if len(data.shape) > 1 else 1}")
            print(f"   • ფაილის ზომა: {os.path.getsize(filepath) / 1024:.2f} KB")
        except:
            pass
    
    def continuous_recording_mode(self, device_index=None, interval_minutes=5):
        """უწყვეტი ჩაწერის რეჟიმი"""
        print(f"\n🔁 უწყვეტი ჩაწერის რეჟიმი: {interval_minutes} წუთის ინტერვალით")
        print("შეაჩერეთ Ctrl+C-ით\n")
        
        recording_count = 0
        
        try:
            while True:
                # დაიწყეთ ახალი ჩაწერა
                self.start_recording(device_index)
                
                # დაელოდეთ მითითებულ დროს
                time.sleep(interval_minutes * 60)
                
                # შეაჩერეთ და შეინახეთ
                self.stop_recording(auto_save=True)
                recording_count += 1
                
                print(f"\n🔄 მომდევნო ჩაწერა იწყება 10 წამში...")
                time.sleep(10)
                
        except KeyboardInterrupt:
            print("\n⏹️  უწყვეტი ჩაწერა შეჩერებულია")
            if self.recording:
                self.stop_recording(auto_save=True)
    
    def voice_activation_mode(self, device_index=None, threshold=500):
        """ხმით აქტივაციის რეჟიმი"""
        print(f"\n🎙️  ხმით აქტივაციის რეჟიმი (თრეშჰოლდი: {threshold})")
        print("ჩაწერა დაიწყება როცა ხმა გამოვა")
        print("შეაჩერეთ Ctrl+C-ით\n")
        
        p = pyaudio.PyAudio()
        
        try:
            stream = p.open(
                format=self.format,
                channels=1,
                rate=self.sample_rate,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=self.chunk_size
            )
            
            is_recording = False
            silence_counter = 0
            max_silence = 20  # 2 წამი სიჩუმის შემდეგ შეჩერება
            
            while True:
                data = stream.read(self.chunk_size, exception_on_overflow=False)
                audio_array = np.frombuffer(data, dtype=np.int16)
                
                rms = np.sqrt(np.mean(audio_array**2))
                
                if rms > threshold and not is_recording:
                    # დაიწყეთ ჩაწერა
                    print(f"🔊 ხმა ნაპოვნია! RMS: {rms:.0f}")
                    self.start_recording(device_index)
                    is_recording = True
                    silence_counter = 0
                    
                elif is_recording:
                    if rms < threshold:
                        silence_counter += 1
                        if silence_counter > max_silence:
                            # შეაჩერეთ ჩაწერა
                            print(f"🔇 სიჩუმე {max_silence/10} წამი - ჩაწერა შეჩერებულია")
                            self.stop_recording(auto_save=True)
                            is_recording = False
                    else:
                        silence_counter = 0
                        
        except KeyboardInterrupt:
            print("\n⏹️  ხმით აქტივაცია შეჩერებულია")
        finally:
            stream.stop_stream()
            stream.close()
            p.terminate()
    
    def show_menu(self):
        """მენიუს ჩვენება"""
        while True:
            print("\n" + "=" * 50)
            print("🎧 BLUETOOTH HEADSET RECORDER MENU")
            print("=" * 50)
            print("1. აჩვენეთ ავდიო მოწყობილობები")
            print("2. მოძებნეთ ბლუთუზ მოწყობილობები")
            print("3. დაიწყეთ ჩაწერა")
            print("4. უწყვეტი ჩაწერის რეჟიმი")
            print("5. ხმით აქტივაციის რეჟიმი")
            print("6. შეაჩერეთ ჩაწერა")
            print("7. შეინახეთ მიმდინარე ჩაწერა")
            print("8. გამოსვლა")
            print("=" * 50)
            
            choice = input("\nაირჩიეთ ოპერაცია (1-8): ").strip()
            
            if choice == "1":
                self.list_audio_devices()
                
            elif choice == "2":
                bluetooth_devices = self.find_bluetooth_device()
                if bluetooth_devices:
                    print("\n🎧 ნაპოვნია ბლუთუზ მოწყობილობები:")
                    for i, device in enumerate(bluetooth_devices):
                        print(f"  {i+1}. {device['name']} (ინდექსი: {device['index']})")
                    print(f"\nგამოიყენეთ ინდექსი: {bluetooth_devices[0]['index']}")
                else:
                    print("❌ ბლუთუზ მოწყობილობები არ მოიძებნა!")
                    
            elif choice == "3":
                device_index = input("შეიყვანეთ მოწყობილობის ინდექსი (დატოვეთ ცარიელი ნაგულისხმევისთვის): ")
                if device_index:
                    self.start_recording(int(device_index))
                else:
                    self.start_recording()
                    
            elif choice == "4":
                device_index = input("შეიყვანეთ მოწყობილობის ინდექსი: ")
                interval = input("ინტერვალი წუთებში (ნაგულისხმევი: 5): ")
                interval = int(interval) if interval else 5
                
                if device_index:
                    self.continuous_recording_mode(int(device_index), interval)
                else:
                    self.continuous_recording_mode(None, interval)
                    
            elif choice == "5":
                device_index = input("შეიყვანეთ მოწყობილობის ინდექსი: ")
                threshold = input("ხმის თრეშჰოლდი (ნაგულისხმევი: 500): ")
                threshold = int(threshold) if threshold else 500
                
                if device_index:
                    self.voice_activation_mode(int(device_index), threshold)
                else:
                    self.voice_activation_mode(None, threshold)
                    
            elif choice == "6":
                self.stop_recording()
                
            elif choice == "7":
                filename = input("შეიყვანეთ ფაილის სახელი (ნაგულისხმევი: ავტომატური): ")
                if filename:
                    self.save_recording(filename)
                else:
                    self.save_recording()
                    
            elif choice == "8":
                if self.recording:
                    self.stop_recording(auto_save=True)
                print("\n👋 გამომშვიდობება!")
                break
                
            else:
                print("❌ არასწორი არჩევანი!")

def main():
    """მთავარი ფუნქცია"""
    print("=" * 60)
    print("🎧 BLUETOOTH HEADSET VOICE RECORDER")
    print("=" * 60)
    print("ეს აპი ჩაიწერს ხმას ბლუთუზ ყურსასმენიდან")
    print("მუშაობს Windows/Mac/Linux სისტემებზე")
    print("=" * 60)
    
    try:
        recorder = BluetoothHeadsetRecorder()
        recorder.show_menu()
        
    except KeyboardInterrupt:
        print("\n\n⏹️  პროგრამა შეჩერებულია მომხმარებლის მიერ")
    except Exception as e:
        print(f"\n❌ კრიტიკული შეცდომა: {e}")

if __name__ == "__main__":
    main()￼Enter
