package com.itheima.consullant.tools;

import com.itheima.consullant.pojo.Reservation;
import com.itheima.consullant.service.ReservationService;
import dev.langchain4j.agent.tool.P;
import dev.langchain4j.agent.tool.Tool;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

@Component
public class ReservationTool {
    @Autowired
    private ReservationService reservationService;

    //1.工具方法：添加预约信息
    @Tool("预约糖尿病一对一健康咨询服务")
    public void addReservation(
        @P("患者姓名") String name,
        @P("患者性别") String gender,
        @P("患者手机号") String phone,
        @P("预约时间，格式为：yyyy-MM-dd'T'HH:mm") String communicationTime,
        @P("患者所在城市") String city,
        @P("患者血糖情况") String bloodSugar,
        @P("患者患病时长") String diseaseDuration
        ){
            Reservation reservation = new Reservation();
            reservation.setName(name);
            reservation.setGender(gender);
            reservation.setPhone(phone);
            reservation.setCommunicationTime(java.time.LocalDateTime.parse(communicationTime));
            reservation.setCity(city);
            reservation.setBloodSugar(bloodSugar);
            reservation.setDiseaseDuration(diseaseDuration);
            reservationService.insert(reservation);
    }

    //2.工具方法，查询预约方法
    @Tool("查询预约信息")
    public Reservation findByPhone(@P("手机号") String phone){
        return reservationService.findByPhone(phone);
    }
}

