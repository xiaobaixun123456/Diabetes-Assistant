package com.itheima.consullant.pojo;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;

@Data
@NoArgsConstructor
@AllArgsConstructor

public class Reservation {
    private Long id;
    private String name;
    private String gender;
    private String phone;
    private LocalDateTime communicationTime;
    private String city;
    private String bloodSugar;
    private String diseaseDuration;
    
    public void setId(Long id) {
        this.id = id;
    }
    
    public void setName(String name) {
        this.name = name;
    }
    
    public void setGender(String gender) {
        this.gender = gender;
    }
    
    public void setPhone(String phone) {
        this.phone = phone;
    }
    
    public void setCommunicationTime(LocalDateTime communicationTime) {
        this.communicationTime = communicationTime;
    }
    
    public void setCity(String city) {
        this.city = city;
    }
    
    public void setBloodSugar(String bloodSugar) {
        this.bloodSugar = bloodSugar;
    }
    
    public void setDiseaseDuration(String diseaseDuration) {
        this.diseaseDuration = diseaseDuration;
    }
}
