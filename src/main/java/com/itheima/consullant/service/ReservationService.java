package com.itheima.consullant.service;

import com.itheima.consullant.mapper.ReservationMapper;
import com.itheima.consullant.pojo.Reservation;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

@Service
public class ReservationService {
    @Autowired
    private ReservationMapper reservationMapper;
    //1.添加预约方法
    public void insert(Reservation reservation){
            reservationMapper.insert(reservation);
    }

    //2.根据手机号查询预约方法
    public Reservation findByPhone(String phone){
        return reservationMapper.findByPhone(phone);
    }
}
