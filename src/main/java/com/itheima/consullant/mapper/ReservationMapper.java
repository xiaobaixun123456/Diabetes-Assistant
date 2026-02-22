package com.itheima.consullant.mapper;


import com.itheima.consullant.pojo.Reservation;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface ReservationMapper {

    //1.添加预约信息
    @Insert("insert into reservation(name,gender,phone,communication_time,city,blood_sugar,disease_duration) values(#{name},#{gender},#{phone},#{communicationTime},#{city},#{bloodSugar},#{diseaseDuration})")
    void insert(Reservation  reservation);
    //2.根据手机号查询信息
    @Select("select * from reservation where phone=#{phone}")
    Reservation findByPhone(String phone);
}
